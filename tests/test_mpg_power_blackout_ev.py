# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-017A blackout evacuation, shared LFP BESS, rooftop PV & moving-pallet EV charging screen."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_electrical import (
    MPG_ELECTRICAL_INPUT_REL,
    load_mpg_electrical_input,
)
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.mpg_power_blackout_ev import (
    MPG_POWER_BLACKOUT_EV_DRAWING_FILE,
    MPG_POWER_BLACKOUT_EV_SCHEMA,
    calculate_mpg_power_blackout_ev,
    export_mpg_power_blackout_ev,
    mpg_power_blackout_ev_result_json,
    render_mpg_power_blackout_ev_drawing,
    solve_bfs_full_evacuation,
    solve_lfp_quadratic_discharge,
)
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
MPG_ELEC_INPUT = ROOT / MPG_ELECTRICAL_INPUT_REL
SCHEMA_PATH = ROOT / "schemas/mpg-power-blackout-ev-result.schema.json"


class MpgPowerBlackoutEvTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.elec_in = load_mpg_electrical_input(MPG_ELEC_INPUT)
        cls.result = calculate_mpg_power_blackout_ev(cls.mech_in, cls.elec_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_POWER_BLACKOUT_EV_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-017A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["powerBlackoutEvDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_POWER_BLACKOUT_EV_DRAWING_FILE])
        for tid in (
            "DI-MPG-CAP-001",
            "DI-MPG-HYD-P001",
            "IF-MPG-ELC-001",
            "IF-MPG-ELC-002",
            "HZ-MPG-001",
            "HZ-MPG-009",
            "SR-MPG-002",
            "SR-MPG-004",
            "SR-MPG-011",
        ):
            self.assertIn(tid, r["traceIds"])

    def test_exact_bfs_evacuation_and_energy_conservation_parity(self) -> None:
        sm = self.result["summary"]
        self.assertIs(sm["evacuationEnergyParityVerified"], True)
        self.assertEqual(sm["twoLevelEvacTotalMoves"], 7)
        self.assertEqual(sm["fourLevelEvacTotalMoves"], 36)
        self.assertIs(sm["manualBypassTrapsVehiclesBothConfigs"], True)
        self.assertEqual(sm["twoLevelManualRescuedOfFive"], 3)
        self.assertEqual(sm["fourLevelManualRescuedOfSeven"], 1)
        self.assertIs(sm["small2kWhUpsEvacuates100PctBothConfigs"], True)
        self.assertGreater(sm["sharedLfp30kWhEvacuations2L"], 500)
        self.assertGreater(sm["sharedLfp30kWhEvacuations4L"], 100)
        self.assertLess(sm["twoLevelEvacDcEnergy_kWh"], 0.1)
        self.assertLess(sm["fourLevelEvacDcEnergy_kWh"], 0.3)

        bfs2 = solve_bfs_full_evacuation(2, 3, (0,))
        self.assertEqual(bfs2["totalMoves"], 7)
        self.assertEqual(bfs2["remainingElevatedVehicles"], 0)

    def test_feeder_230v_failure_vs_shared_lfp_bess_and_quadratic_parity(self) -> None:
        sm = self.result["summary"]
        self.assertIs(sm["lfpQuadraticParityVerified"], True)
        self.assertLess(sm["lfpMaxPowerResidual_W"], 1e-9)
        self.assertIs(sm["residential230vDolAndVfdFailDrop"], True)
        self.assertGreater(sm["residential230vDolVoltageDrop_pct"], 15.0)
        self.assertIs(sm["residential230v16aWithLfpPasses"], True)
        self.assertLess(sm["residential230v16aWithLfpVoltageDrop_pct"], 1.0)
        self.assertGreater(sm["lfpSequentialPeakCurrent_A"], 150.0)
        self.assertLess(sm["lfpSequentialPeakCRate"], 0.60)

        curr, vt, i2r, resid = solve_lfp_quadratic_discharge(15000.0)
        self.assertGreater(curr, 0.0)
        self.assertLess(vt, 96.0)
        self.assertGreater(i2r, 0.0)
        self.assertLess(resid, 1e-9)
        with self.assertRaises(ConfigError):
            solve_lfp_quadratic_discharge(1_000_000.0)

    def test_rooftop_pv_standby_dominance_and_dynamic_ev_charging(self) -> None:
        sm = self.result["summary"]
        self.assertAlmostEqual(sm["rooftopPvNameplate_kWp"], 7.2, places=2)
        self.assertLess(sm["pvInteriorColumnLoadIncrease_pct"], 10.0)
        self.assertIs(sm["auxStandbyDominatesAlwaysOnOver75Pct"], True)
        self.assertGreater(sm["sleepModeEnergySavings_pct"], 55.0)
        self.assertIs(sm["pvNetPositiveEvenAt3p0Psh"], True)
        self.assertGreater(sm["temperate4p5PshDailyEvSurplusSleep_kWh"], 20.0)

        self.assertIs(sm["unmanaged5x7p2kWOverloads32AAnd63A"], True)
        self.assertIs(sm["dynamicIec61851Passes32AAnd63A"], True)
        self.assertGreater(sm["dynamic32aOvernightPerStall_kWh"], 30.0)
        self.assertGreater(sm["dynamic63aOvernightPerStall_kWh"], 55.0)
        topos = self.result["movingPalletEvChargingScreen"]["connectorTopologies"]
        self.assertEqual(len(topos), 3)
        self.assertIs(topos[2]["interlockedToSrMpg002Latches"], True)
        self.assertIs(topos[2]["energizedDuringTravel"], False)

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-017A")

        txt1 = mpg_power_blackout_ev_result_json(self.result)
        txt2 = mpg_power_blackout_ev_result_json(calculate_mpg_power_blackout_ev(self.mech_in, self.elec_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_standalone = render_mpg_power_blackout_ev_drawing(self.result, standalone=True)
        svg_embed = render_mpg_power_blackout_ev_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("http://", svg_embed)
        self.assertNotIn("https://", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 115)

        with self.assertRaises(ConfigError):
            calculate_mpg_power_blackout_ev("not-a-model", self.elec_in)  # type: ignore[arg-type]
        with self.assertRaises(ConfigError):
            calculate_mpg_power_blackout_ev(self.mech_in, "not-an-elec")  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory(prefix="oce-mpg17-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_power_blackout_ev(self.mech_in, self.elec_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-017A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_POWER_BLACKOUT_EV_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_power_blackout_ev(self.mech_in, self.elec_in, sym)


if __name__ == "__main__":
    unittest.main()

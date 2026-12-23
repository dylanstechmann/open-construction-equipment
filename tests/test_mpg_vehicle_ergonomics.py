# SPDX-License-Identifier: Apache-2.0
"""Unit tests for AN-MPG-016A vehicle entry ergonomics, Ackermann swept-path, ramp breakover & curb-impact screen."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.mpg_vehicle_ergonomics import (
    MPG_VEHICLE_ERGONOMICS_DRAWING_FILE,
    MPG_VEHICLE_ERGONOMICS_SCHEMA,
    analytical_straight_ramp_clearances,
    calculate_mpg_vehicle_ergonomics,
    export_mpg_vehicle_ergonomics,
    mpg_vehicle_ergonomics_result_json,
    ramp_surface_z,
    render_mpg_vehicle_ergonomics_drawing,
)
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
SCHEMA_PATH = ROOT / "schemas/mpg-vehicle-ergonomics-result.schema.json"


class MpgVehicleErgonomicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.result = calculate_mpg_vehicle_ergonomics(cls.mech_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_and_release_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_VEHICLE_ERGONOMICS_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-016A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertEqual(r["vehicleErgonomicsDesignStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_VEHICLE_ERGONOMICS_DRAWING_FILE])
        for tid in (
            "DI-MPG-ENV-L001",
            "DI-MPG-ENV-D001",
            "DI-MPG-ENV-H001",
            "DI-MPG-PAY-001",
            "DI-MPG-STR-001",
            "HZ-MPG-002",
            "HZ-MPG-008",
            "IF-MPG-MEC-002",
            "IF-MPG-MEC-003",
            "SR-MPG-005",
            "SR-MPG-006",
            "SR-MPG-008",
        ):
            self.assertIn(tid, r["traceIds"])

    def test_analytical_parity_proofs_for_ramps_and_ackermann_radii(self) -> None:
        sm = self.result["summary"]
        self.assertIs(sm["rampAnalyticalParityVerified"], True)
        self.assertLess(sm["rampMaxAnalyticalError_m"], 1e-9)
        self.assertIs(sm["ackermannRadiusParityVerified"], True)
        self.assertLess(sm["ackermannMaxRadiusError_m"], 1e-6)

        # Direct formula check on 0.60 m stub ramp vs low-floor EV sedan (135 mm GC, 150 mm front, 2.88 m WB)
        cf, cu = analytical_straight_ramp_clearances(0.60, 0.180, 2.88, 0.88, 0.150, 0.135)
        self.assertAlmostEqual(cf * 1000.0, -30.0, places=9)
        self.assertAlmostEqual(cu * 1000.0, -7.5, places=9)
        self.assertEqual(ramp_surface_z(-2.0, "DUAL_TRANSITION_RAMP_2p00M"), 0.0)
        self.assertAlmostEqual(ramp_surface_z(-1.5, "DUAL_TRANSITION_RAMP_2p00M"), 0.03, places=9)
        self.assertAlmostEqual(ramp_surface_z(-0.5, "DUAL_TRANSITION_RAMP_2p00M"), 0.15, places=9)
        self.assertAlmostEqual(ramp_surface_z(0.0, "DUAL_TRANSITION_RAMP_2p00M"), 0.18, places=9)
        with self.assertRaises(ConfigError):
            ramp_surface_z(0.0, "UNKNOWN_RAMP")

    def test_portal_cylinder_pinch_and_bay0_cbox_door_trap_findings(self) -> None:
        sm = self.result["summary"]
        self.assertEqual(sm["baseline2LUnfoldedMirrorPinchCount"], 3)
        self.assertAlmostEqual(sm["baseline2LMaxSuvLeftCylMirrorClearance_mm"], -70.0, places=2)
        self.assertIs(sm["mitigated2800AllVehiclesClearUnfoldedMirrors"], True)
        self.assertIs(sm["bay0ForwardCboxTrapsAllVehiclesUnder500mm"], True)
        self.assertAlmostEqual(sm["bay0ForwardMaxSuvDoorGap_mm"], 235.0, places=2)
        self.assertAlmostEqual(sm["bay0ReverseMaxSuvDoorGap_mm"], 550.0, places=2)
        self.assertGreater(sm["bay0ReverseMaxSuvDoorGap_mm"], sm["bay0ForwardMaxSuvDoorGap_mm"] + 250.0)

    def test_entry_ramp_ev_battery_scrape_and_ackermann_reverse_savings(self) -> None:
        sm = self.result["summary"]
        self.assertIs(sm["stubRamp0p60mScrapesEvBatteryPack"], True)
        self.assertLess(sm["stubRamp0p60mEvBatteryClearance_mm"], 0.0)
        self.assertIs(sm["shortRamp1p00mScrapesEvFrontSplitter"], True)
        self.assertIs(sm["standardRamp1p50mPassesAllVehicles"], True)
        self.assertGreater(sm["dualTransition2p00mEvMinUnderbody_mm"], 50.0)

        self.assertIs(sm["reverseStrictlyTighterThanForwardAllCases"], True)
        self.assertGreater(sm["baseline2LForwardMaxSuvAisle_m"], 8.0)
        self.assertLess(sm["baseline2LReverseMaxSuvAisle_m"], 6.5)
        self.assertGreater(sm["reverseInAisleReductionMaxSuv_m"], 2.0)
        self.assertLess(sm["mitigated2800ReverseMaxSuvAisle_m"], sm["baseline2LReverseMaxSuvAisle_m"])

    def test_chock_90mm_climb_threshold_m12_shear_and_rear_bumper_energy(self) -> None:
        sm = self.result["summary"]
        self.assertGreater(sm["maxSuvChock90mmClimbThreshold_mps"], 1.15)
        self.assertLess(sm["maxSuvChock90mmClimbThreshold_mps"], 1.40)
        self.assertAlmostEqual(sm["chockPairM12ShearCapacity_kN"], 121.392, places=3)
        self.assertIs(sm["subClimbAllVehiclesWithinM12ShearCapacity"], True)
        self.assertGreater(sm["subClimb1p2mpsMaxSuvM12SafetyFactor"], 3.0)
        self.assertGreater(sm["pedalError4mpsMaxSuvResidualEnergy_kJ"], 8.0)
        self.assertIs(sm["rearStructuralBumperRecommended"], True)

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-016A")

        txt1 = mpg_vehicle_ergonomics_result_json(self.result)
        txt2 = mpg_vehicle_ergonomics_result_json(calculate_mpg_vehicle_ergonomics(self.mech_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_standalone = render_mpg_vehicle_ergonomics_drawing(self.result, standalone=True)
        svg_embed = render_mpg_vehicle_ergonomics_drawing(self.result, standalone=False)
        self.assertTrue(svg_standalone.isascii())
        self.assertTrue(svg_embed.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_standalone)
        self.assertNotIn("http://", svg_embed)
        self.assertNotIn("https://", svg_embed)
        ET.fromstring(svg_standalone)
        elems = _parse_mpg_svg_elements(svg_embed)
        self.assertGreaterEqual(len(elems), 140)

        with self.assertRaises(ConfigError):
            calculate_mpg_vehicle_ergonomics("not-a-model")  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory(prefix="oce-mpg16-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_vehicle_ergonomics(self.mech_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-016A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_VEHICLE_ERGONOMICS_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_vehicle_ergonomics(self.mech_in, sym)


if __name__ == "__main__":
    unittest.main()

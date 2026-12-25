# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the ACMS-V2 pure-stdlib parametric V0-V4 building-to-machine compiler."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.acms_v2_compiler import (
    ACMS_V2_COMPILER_SCHEMA,
    SUPPORTED_VARIANTS,
    acms_v2_compiler_json,
    compile_acms_v2_building,
    compile_all_acms_v2_variants,
    export_acms_v2_mjcf,
)
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()


class AcmsV2CompilerTests(unittest.TestCase):
    def test_all_five_variants_compile_zero_clash_and_strict_schema(self) -> None:
        schema = load_json(ROOT / "schemas/acms-v2-compiler-output.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-compiler-output.schema.json")

        compiled = compile_all_acms_v2_variants()
        self.assertEqual(tuple(compiled.keys()), SUPPORTED_VARIANTS)

        for vid, doc in compiled.items():
            with self.subTest(variant=vid):
                self.assertEqual(doc["schema"], ACMS_V2_COMPILER_SCHEMA)
                self.assertEqual(doc["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
                self.assertEqual(doc["acceptanceStatus"], "NOT_ASSESSED")
                self.assertEqual(doc["reviewStatus"], "UNREVIEWED")
                self.assertIs(doc["physicalValidationPerformed"], False)
                self.assertEqual(set(doc), set(schema["properties"]))
                _validate_against_local_schema(doc, schema, schema.get("$defs", {}), f"compile-{vid}")
                self.assertTrue(doc["nonDestructiveDryDisassemblyPreserved"])

                vault = doc["structureCompilation"]["funicularVaultThrustCheck"]
                self.assertGreater(vault["peakArchCompressiveStress_Pa"], vault["meanSkewbackCompressiveStress_Pa"])
                self.assertTrue(vault["thrustWithinMiddleThirdZeroTension"])
                self.assertTrue(vault["meetsCompressionSF4p0"])

                pt = doc["structureCompilation"]["postTensioningSchedule"]
                self.assertTrue(pt["within20MPaBlockBearing"])

                spine = doc["serviceSpineCompilation"]
                self.assertEqual(spine["exteriorWallRecess_m"], 0.0)
                self.assertEqual(spine["geometricClashCount"], 0)
                self.assertTrue(spine["zeroClashVerified"])
                self.assertTrue(
                    spine["stage5MaintenanceReachabilityGraph"]["allBaysMachineReachableWithoutWallDemolition"]
                )

                dag = doc["buildScheduleDag"]
                self.assertEqual(dag["zoneConflictCount"], 0)
                self.assertEqual(dag["machineConflictCount"], 0)
                self.assertTrue(dag["collisionFreeScheduleVerified"])

                raw = acms_v2_compiler_json(doc)
                self.assertTrue(raw.isascii())
                mjcf = export_acms_v2_mjcf(doc)
                self.assertTrue(mjcf.isascii())
                root_xml = ET.fromstring(mjcf)
                self.assertEqual(root_xml.tag, "mujoco")
                self.assertIn('1.750 0.720"', mjcf)
                self.assertIn('euler="0 0 90.0"', mjcf)

    def test_v2_mansion_v3_bunker_and_v4_apartment_specifics(self) -> None:
        v2 = compile_acms_v2_building("V2")
        self.assertLessEqual(v2["buildScheduleDag"]["criticalPathMakespan_h"], 72.0)
        self.assertGreaterEqual(v2["buildScheduleDag"]["criticalPathMakespan_h"], 40.0)

        v3 = compile_acms_v2_building("V3")
        self.assertEqual(v3["buildScheduleDag"]["machineConflictCount"], 0)
        self.assertAlmostEqual(v3["buildScheduleDag"]["criticalPathMakespan_h"], 181.79, places=2)
        from open_construction_equipment.acms_v2_physics import solve_variant_thermodynamics_and_cycle
        thermo_all = solve_variant_thermodynamics_and_cycle()["variants"]
        thermo_v2 = thermo_all["V2"]["acmsV2MachineNative"]
        thermo_v3 = thermo_all["V3"]["acmsV2MachineNative"]
        self.assertAlmostEqual(v3["buildScheduleDag"]["criticalPathMakespan_h"], thermo_v3["autonomousBuildDuration_h"], places=2)
        v3_passive_ids = {row["id"] for row in thermo_v3["passiveBreakdown"]}
        v3_al = next(row for row in thermo_v3["passiveBreakdown"] if row["id"] == "recycled_al_extrusions")
        v2_al = next(row for row in thermo_v2["passiveBreakdown"] if row["id"] == "recycled_al_extrusions")
        self.assertIn("bulkhead/hatch frames", v3_al["label"].lower())
        self.assertIn("window frames", v2_al["label"].lower())
        self.assertNotIn("recycled_cullet_glazing", v3_passive_ids)
        self.assertIn("dual_hdpe_geomembrane", v3_passive_ids)
        self.assertIn("helical_uplift_anchors", v3_passive_ids)
        self.assertIn("outer_drainage_gallery_blocks", v3_passive_ids)
        for row in thermo_v3["passiveBreakdown"] + thermo_v3["activeMepBreakdown"]:
            for forbidden in ("window", "glazing"):
                self.assertNotIn(forbidden, row["id"].lower())
                self.assertNotIn(forbidden, row["label"].lower())
        self.assertFalse(any("glazing cassette" in t["name"].lower() for t in v3["buildScheduleDag"]["tasks"]))
        self.assertFalse(
            any(
                "window" in t["name"].lower() or "glazing" in t["name"].lower()
                for t in v3["buildScheduleDag"]["tasks"]
            )
        )
        bnk = v3["variantSpecials"]["bunkerHydrostaticAndWaterproofing"]
        self.assertIsNotNone(bnk)
        self.assertEqual(bnk["helicalAnchorCount"], 144)
        self.assertEqual(bnk["hydrostaticHeadAboveBaseSlab_m"], 2.0)
        self.assertGreaterEqual(bnk["upliftSafetyFactorAnchorsOnly"], 1.5)
        self.assertTrue(bnk["inspectableFromOuterGalleryWithoutExcavation"])
        self.assertIn("UNRESOLVED", bnk["nonHabitableGatesStatus"])

        v4 = compile_acms_v2_building("V4")
        apt = v4["variantSpecials"]["apartmentCoreClimbing"]
        self.assertIsNotNone(apt)
        self.assertEqual(apt["storeys"], 6)
        self.assertEqual(apt["mSetMastClimbSteps"], 6)
        self.assertTrue(apt["pressurizedTwoStairCoreIncluded"])

    def test_invalid_variant_or_seismic_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            compile_acms_v2_building("V9")
        with self.assertRaises(ConfigError):
            compile_acms_v2_building("V2", seismic_design_category="Z")
        with self.assertRaises(ConfigError):
            compile_acms_v2_building("V2", seismic_detailing="invalid_mode")


if __name__ == "__main__":
    unittest.main()

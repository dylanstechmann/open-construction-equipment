# SPDX-License-Identifier: Apache-2.0
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment.bunker import (
    calculate_multilevel_quantities,
    construction_energy_export,
    construction_resource_export,
    construction_resource_json,
    load_bunker_registers,
    load_multilevel_bunker_input,
    multilevel_construction_resource_export,
    multilevel_construction_resource_json,
    parse_multilevel_bunker_input,
    validate_multilevel_construction_resource_export,
)
from open_construction_equipment.config import ConfigError
from open_construction_equipment.validation import repository_root

ROOT = repository_root()
INPUT = ROOT / "examples/bunker/synthetic-bunker01-multilevel.json"
CONSTRUCTION = ROOT / "projects/bunker01/construction"
SCHEMA = ROOT / "schemas/bunker-construction-resource.schema.json"


class MultilevelBunkerTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(INPUT.read_text(encoding="utf-8"))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.temp_path = Path(self.temp.name)
        self.input = parse_multilevel_bunker_input(copy.deepcopy(self.data))
        self.registers = load_bunker_registers(
            CONSTRUCTION / "work-breakdown.csv",
            CONSTRUCTION / "quality-gates.csv",
            CONSTRUCTION / "fleet-register.csv",
        )

    def export(self):
        return multilevel_construction_resource_export(
            self.input.base, self.input.multilevel, self.registers,
        )

    def test_multilevel_export_is_deterministic_and_blocked(self):
        first = self.export()
        second = self.export()
        self.assertEqual(multilevel_construction_resource_json(first),
                         multilevel_construction_resource_json(second))
        self.assertEqual(first["exportId"], "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL")
        self.assertEqual(first["exportType"], "SYNTHETIC_MULTILEVEL_CONSTRUCTION_RESOURCE_EXPORT")
        self.assertEqual(first["levelCount"], 3)
        self.assertEqual(first["status"], "SYNTHETIC_UNREVIEWED")
        self.assertEqual(first["resourceScope"], "ONE_TIME_CONSTRUCTION_ONLY")
        self.assertEqual(first["readinessStatus"], "BLOCKED_UNRESOLVED_HUMAN_GATES")
        self.assertEqual(first["unresolvedGateIds"], [f"BG-{index:03d}" for index in range(1, 16)])
        self.assertIs(first["constructionAuthorized"], False)
        self.assertIs(first["physicalValidationPerformed"], False)
        self.assertIs(first["habitatDailyOperatingDemandIncluded"], False)
        self.assertIs(first["habitable"], False)
        self.assertIs(first["nonHabitable"], True)
        self.assertIs(first["constructionBlocked"], True)
        self.assertEqual(first["constructionEnergy"],
                         construction_energy_export(
                             self.input.base, self.registers,
                             plan_path="examples/bunker/synthetic-bunker01-multilevel.json",
                         ))
        self.assertEqual(first["constructionEnergy"]["sources"][0]["canonicalPath"],
                         "examples/bunker/synthetic-bunker01-multilevel.json")
        transport = first["verticalTransportEnergy"]
        self.assertEqual(transport["estimateStatus"], "MODELED_SYNTHETIC")
        self.assertEqual(transport["liftServedLevels"], 3)
        self.assertEqual(transport["modeledElectricEnergyPerLevel_kWh"], 4)
        self.assertEqual(transport["modeledOnlyTotal_kWh"], 12)
        self.assertIs(transport["includedInConstructionEnergySubtotal"], False)
        self.assertEqual(len(first["sources"]), 4)
        self.assertEqual(first["sources"][3]["sourceId"], "BUNKER-01-MULTILEVEL-DECLARATION")
        self.assertEqual(first["sources"][3]["role"], "MULTILEVEL_DECLARATION")
        self.assertEqual(first["planRevision"], first["constructionEnergy"]["sources"][0]["revision"])

    def test_per_level_and_circulation_arithmetic_matches_independent_recomputation(self):
        export = self.export()
        g = self.data["geometry"]
        declared = self.data["multilevel"]
        count = declared["levelCount"]
        length = g["internalLength_m"]
        width = g["internalWidth_m"]
        height = g["internalHeight_m"]
        wall = g["wallThickness_m"]
        floor = g["floorThickness_m"]
        roof = g["roofThickness_m"]
        working = g["workingSpace_m"]
        drainage = g["drainageLayer_m"]
        cover = g["roofCover_m"]
        concrete_waste = self.data["wasteModel"]["concreteWasteFraction"]
        waterproof_waste = self.data["wasteModel"]["waterproofingWasteFraction"]
        bulking = self.data["soilModel"]["looseBulkingFactor"]
        compaction = self.data["soilModel"]["compactedToInSituRatio"]

        external_length = length + 2 * wall
        external_width = width + 2 * wall
        footprint = external_length * external_width
        module = floor + height
        total_height = count * module + roof
        floor_volume = footprint * floor
        roof_volume = footprint * roof
        wall_shell = footprint * height - length * width * height

        shaft = declared["liftShaft"]
        shaft_length = shaft["internalLength_m"] + 2 * shaft["wallThickness_m"]
        shaft_width = shaft["internalWidth_m"] + 2 * shaft["wallThickness_m"]
        shaft_cross = shaft_length * shaft_width - shaft["internalLength_m"] * shaft["internalWidth_m"]
        shaft_per_level = shaft_cross * module

        stair = declared["egressStair"]
        flight_plan = stair["clearWidth_m"] * stair["horizontalRunPerFlight_m"]
        flight_per_level = flight_plan * stair["waistThickness_m"]
        landing_per_level = stair["landingArea_m2"] * stair["landingThickness_m"]

        floor_total = count * floor_volume
        wall_total = count * wall_shell
        shaft_total = count * shaft_per_level
        flight_total = count * flight_per_level
        landing_total = count * landing_per_level
        circulation = shaft_total + flight_total + landing_total
        gross = floor_total + roof_volume + wall_total + circulation
        adjusted = gross * (1 + concrete_waste)

        excavation_length = external_length + 2 * working
        excavation_width = external_width + 2 * working
        excavation_depth = drainage + total_height + cover
        excavation_footprint = excavation_length * excavation_width
        excavation_volume = excavation_footprint * excavation_depth
        drainage_volume = excavation_footprint * drainage
        displacement = footprint * total_height
        backfill = excavation_volume - displacement - drainage_volume
        required_in_situ = backfill / compaction
        excess_in_situ = excavation_volume - required_in_situ
        excess_loose = max(0.0, excess_in_situ) * bulking
        deficit = max(0.0, -excess_in_situ)
        waterproof_net = footprint + 2 * (external_length + external_width) * total_height
        waterproof_adjusted = waterproof_net * (1 + waterproof_waste)

        quantities = export["quantities"]
        geometry = quantities["geometry"]
        self.assertAlmostEqual(geometry["externalLength_m"], external_length, places=12)
        self.assertAlmostEqual(geometry["externalWidth_m"], external_width, places=12)
        self.assertAlmostEqual(geometry["totalStructureHeight_m"], total_height, places=12)
        self.assertAlmostEqual(geometry["externalFootprint_m2"], footprint, places=12)
        self.assertAlmostEqual(geometry["excavationLength_m"], excavation_length, places=12)
        self.assertAlmostEqual(geometry["excavationWidth_m"], excavation_width, places=12)
        self.assertAlmostEqual(geometry["excavationDepth_m"], excavation_depth, places=12)
        self.assertAlmostEqual(geometry["excavationFootprint_m2"], excavation_footprint, places=12)
        self.assertAlmostEqual(geometry["excavationVolume_m3"], excavation_volume, places=12)
        self.assertAlmostEqual(geometry["enclosureDisplacement_m3"], displacement, places=12)

        concrete = quantities["concrete"]
        self.assertAlmostEqual(concrete["floorVolume_m3"], floor_total, places=12)
        self.assertAlmostEqual(concrete["roofVolume_m3"], roof_volume, places=12)
        self.assertAlmostEqual(concrete["wallShellVolume_m3"], wall_total, places=12)
        self.assertAlmostEqual(concrete["liftShaftWallVolume_m3"], shaft_total, places=12)
        self.assertAlmostEqual(concrete["egressStairFlightVolume_m3"], flight_total, places=12)
        self.assertAlmostEqual(concrete["egressStairLandingVolume_m3"], landing_total, places=12)
        self.assertAlmostEqual(concrete["circulationConcreteVolume_m3"], circulation, places=12)
        self.assertAlmostEqual(concrete["grossVolume_m3"], gross, places=12)
        self.assertAlmostEqual(concrete["theoreticalAdjustedVolume_m3"], adjusted, places=12)
        self.assertIs(concrete["orderQuantity"], False)

        earthworks = quantities["earthworks"]
        self.assertAlmostEqual(earthworks["drainageLayerGrossVolume_m3"], drainage_volume, places=12)
        self.assertAlmostEqual(earthworks["nominalCompactedBackfillVolume_m3"], backfill, places=12)
        self.assertAlmostEqual(earthworks["looseExcavatedSpoilVolume_m3"],
                               excavation_volume * bulking, places=12)
        self.assertAlmostEqual(earthworks["inSituEquivalentRequiredForBackfill_m3"],
                               required_in_situ, places=12)
        self.assertAlmostEqual(earthworks["excessInSituVolume_m3"], excess_in_situ, places=12)
        self.assertAlmostEqual(earthworks["excessLooseHaulOffVolume_m3"], excess_loose, places=12)
        self.assertAlmostEqual(earthworks["mathematicalInSituDeficitVolume_m3"], deficit, places=12)
        self.assertIs(earthworks["borrowOrHaulDecisionMade"], False)

        waterproofing = quantities["waterproofing"]
        self.assertAlmostEqual(waterproofing["netArea_m2"], waterproof_net, places=12)
        self.assertAlmostEqual(waterproofing["wasteAdjustedArea_m2"], waterproof_adjusted, places=12)

        multilevel = quantities["multilevel"]
        self.assertEqual(multilevel["levelCount"], count)
        self.assertAlmostEqual(multilevel["levelModuleHeight_m"], module, places=12)
        self.assertAlmostEqual(multilevel["totalStructureHeight_m"], total_height, places=12)
        self.assertEqual(len(multilevel["levels"]), count)
        for index, level in enumerate(multilevel["levels"], 1):
            level_roof = roof_volume if index == count else 0.0
            self.assertEqual(level["levelIndex"], index)
            self.assertAlmostEqual(level["floorSlabVolume_m3"], floor_volume, places=12)
            self.assertAlmostEqual(level["wallShellVolume_m3"], wall_shell, places=12)
            self.assertAlmostEqual(level["liftShaftWallVolume_m3"], shaft_per_level, places=12)
            self.assertAlmostEqual(level["egressStairFlightVolume_m3"], flight_per_level, places=12)
            self.assertAlmostEqual(level["egressStairLandingVolume_m3"], landing_per_level, places=12)
            self.assertAlmostEqual(level["roofVolume_m3"], level_roof, places=12)
            self.assertAlmostEqual(
                level["levelConcreteVolume_m3"],
                floor_volume + wall_shell + shaft_per_level + flight_per_level + landing_per_level + level_roof,
                places=12,
            )

        shaft_summary = multilevel["liftShaft"]
        self.assertAlmostEqual(shaft_summary["externalLength_m"], shaft_length, places=12)
        self.assertAlmostEqual(shaft_summary["externalWidth_m"], shaft_width, places=12)
        self.assertAlmostEqual(shaft_summary["wallCrossSectionArea_m2"], shaft_cross, places=12)
        self.assertEqual(shaft_summary["servedLevelCount"], count)
        self.assertAlmostEqual(shaft_summary["wallVolume_m3"], shaft_total, places=12)
        stair_summary = multilevel["egressStair"]
        self.assertEqual(stair_summary["flightCount"], count)
        self.assertEqual(stair_summary["landingCount"], count)
        self.assertAlmostEqual(stair_summary["flightPlanArea_m2"], flight_plan, places=12)
        self.assertAlmostEqual(stair_summary["flightVolume_m3"], flight_total, places=12)
        self.assertAlmostEqual(stair_summary["landingVolume_m3"], landing_total, places=12)

        totals = multilevel["totals"]
        self.assertAlmostEqual(totals["floorSlabVolume_m3"], floor_total, places=12)
        self.assertAlmostEqual(totals["wallShellVolume_m3"], wall_total, places=12)
        self.assertAlmostEqual(totals["roofVolume_m3"], roof_volume, places=12)
        self.assertAlmostEqual(totals["liftShaftWallVolume_m3"], shaft_total, places=12)
        self.assertAlmostEqual(totals["egressStairFlightVolume_m3"], flight_total, places=12)
        self.assertAlmostEqual(totals["egressStairLandingVolume_m3"], landing_total, places=12)
        self.assertAlmostEqual(totals["circulationConcreteVolume_m3"], circulation, places=12)
        self.assertAlmostEqual(totals["grossConcreteVolume_m3"], gross, places=12)

    def test_vertical_transport_unknown_preserves_nulls(self):
        data = copy.deepcopy(self.data)
        data["multilevel"]["verticalTransport"]["electricEnergyPerLevel_kWh"] = None
        model = parse_multilevel_bunker_input(data)
        export = multilevel_construction_resource_export(model.base, model.multilevel, self.registers)
        transport = export["verticalTransportEnergy"]
        self.assertEqual(transport["estimateStatus"], "UNKNOWN")
        self.assertIsNone(transport["modeledElectricEnergyPerLevel_kWh"])
        self.assertIsNone(transport["modeledOnlyTotal_kWh"])
        self.assertIs(transport["includedInConstructionEnergySubtotal"], False)
        energy = export["constructionEnergy"]
        self.assertEqual(energy["unknownWorkPackageCount"], 14)
        self.assertEqual(energy["unknownFleetIds"], ["BF-006"])
        for row in energy["workPackages"]:
            if row["estimateStatus"] == "UNKNOWN":
                self.assertIsNone(row["electricEnergy_kWh"])
        self.assertEqual(export["unresolvedGateIds"], [f"BG-{index:03d}" for index in range(1, 16)])
        self.assertIs(export["habitable"], False)
        self.assertIs(export["nonHabitable"], True)
        self.assertIs(export["constructionBlocked"], True)

        zeroed = copy.deepcopy(data)
        zeroed["multilevel"]["verticalTransport"]["electricEnergyPerLevel_kWh"] = 0
        with self.assertRaises(ConfigError):
            parse_multilevel_bunker_input(zeroed)

    def test_multilevel_runtime_rejects_tampering(self):
        original = self.export()
        attacks = []
        level_volume = copy.deepcopy(original)
        level_volume["quantities"]["multilevel"]["levels"][0]["floorSlabVolume_m3"] += 1
        attacks.append(level_volume)
        gross = copy.deepcopy(original)
        gross["quantities"]["concrete"]["grossVolume_m3"] = 0
        attacks.append(gross)
        transport = copy.deepcopy(original)
        transport["verticalTransportEnergy"]["modeledOnlyTotal_kWh"] = 0
        attacks.append(transport)
        count = copy.deepcopy(original)
        count["levelCount"] = 4
        attacks.append(count)
        habitable = copy.deepcopy(original)
        habitable["habitable"] = True
        attacks.append(habitable)
        blocked = copy.deepcopy(original)
        blocked["constructionBlocked"] = False
        attacks.append(blocked)
        non_habitable = copy.deepcopy(original)
        non_habitable["nonHabitable"] = False
        attacks.append(non_habitable)
        sources = copy.deepcopy(original)
        sources["sources"].pop()
        attacks.append(sources)
        location = copy.deepcopy(original)
        location["siteLocation"] = "prohibited"
        attacks.append(location)
        shaft_fit = copy.deepcopy(original)
        shaft_fit["quantityInputs"]["multilevel"]["liftShaft"]["wallThickness_m"] = 2
        attacks.append(shaft_fit)
        for index, export in enumerate(attacks):
            with self.subTest(attack=index):
                with self.assertRaises(ConfigError):
                    validate_multilevel_construction_resource_export(export)
        with self.assertRaises(ConfigError):
            construction_resource_json(original)

    def test_multilevel_export_rejects_single_level_plan_source(self):
        export = self.export()
        single_level_path = "examples/bunker/synthetic-bunker01.json"
        swapped = copy.deepcopy(export)
        swapped["sources"][0]["canonicalPath"] = single_level_path
        swapped["constructionEnergy"]["sources"][0]["canonicalPath"] = single_level_path
        with self.assertRaisesRegex(ConfigError, "canonicalPath must be"):
            validate_multilevel_construction_resource_export(swapped)
        with self.assertRaises(ConfigError):
            multilevel_construction_resource_json(swapped)

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_construction_resource_schema_conditionals(self):
        import jsonschema

        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        single_level = construction_resource_export(self.input.base, self.registers)
        multilevel = self.export()
        validator.validate(single_level)
        validator.validate(multilevel)

        for key in ("levelCount", "verticalTransportEnergy"):
            tampered = copy.deepcopy(multilevel)
            del tampered[key]
            with self.subTest(missing=key), self.assertRaises(jsonschema.ValidationError):
                validator.validate(tampered)
        for key in ("habitable", "nonHabitable", "constructionBlocked"):
            tampered = copy.deepcopy(multilevel)
            del tampered[key]
            with self.subTest(boundary_flag=key), self.assertRaises(jsonschema.ValidationError):
                validator.validate(tampered)
        for key in ("quantityInputs", "quantities"):
            tampered = copy.deepcopy(multilevel)
            del tampered[key]["multilevel"]
            with self.subTest(missing=f"{key}.multilevel"), self.assertRaises(jsonschema.ValidationError):
                validator.validate(tampered)

        three_sources = copy.deepcopy(multilevel)
        three_sources["sources"].pop()
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(three_sources)
        four_sources = copy.deepcopy(single_level)
        four_sources["sources"].append(copy.deepcopy(multilevel["sources"][3]))
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(four_sources)

        for export, plan_path in (
            (single_level, "examples/bunker/synthetic-bunker01-multilevel.json"),
            (multilevel, "examples/bunker/synthetic-bunker01.json"),
        ):
            swapped = copy.deepcopy(export)
            swapped["sources"][0]["canonicalPath"] = plan_path
            swapped["constructionEnergy"]["sources"][0]["canonicalPath"] = plan_path
            with self.subTest(swapped_path=plan_path), self.assertRaises(jsonschema.ValidationError):
                validator.validate(swapped)

    def test_multilevel_schema_shape_matches_export(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        export = self.export()
        self.assertFalse(schema["additionalProperties"])
        self.assertTrue(set(schema["required"]).issubset(export))
        self.assertTrue(set(export).issubset(schema["properties"]))
        self.assertIn(export["exportId"], schema["properties"]["exportId"]["enum"])
        self.assertIn(export["exportType"], schema["properties"]["exportType"]["enum"])
        self.assertEqual(schema["properties"]["levelCount"]["type"], "integer")
        self.assertIs(schema["properties"]["habitable"]["const"], False)
        self.assertIs(schema["properties"]["nonHabitable"]["const"], True)
        self.assertIs(schema["properties"]["constructionBlocked"]["const"], True)
        definitions = schema["$defs"]
        checks = (
            ("multilevelInputs", export["quantityInputs"]["multilevel"]),
            ("multilevelQuantities", export["quantities"]["multilevel"]),
            ("levelQuantities", export["quantities"]["multilevel"]["levels"][0]),
            ("liftShaftQuantities", export["quantities"]["multilevel"]["liftShaft"]),
            ("egressStairQuantities", export["quantities"]["multilevel"]["egressStair"]),
            ("multilevelTotals", export["quantities"]["multilevel"]["totals"]),
            ("verticalTransportEnergy", export["verticalTransportEnergy"]),
        )
        for name, value in checks:
            with self.subTest(definition=name):
                definition = definitions[name]
                self.assertFalse(definition["additionalProperties"])
                self.assertEqual(set(definition["required"]), set(value))
                self.assertEqual(set(definition["properties"]), set(value))
        for key in ("liftShaft", "egressStair", "verticalTransport", "provenance"):
            definition = definitions["multilevelInputs"]["properties"][key]
            if "$ref" in definition:
                continue
            self.assertFalse(definition["additionalProperties"])

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema package unavailable")
    def test_optional_multilevel_jsonschema_validation(self):
        import jsonschema

        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        export = self.export()
        validator.validate(export)
        validator.validate(
            multilevel_construction_resource_export(
                self.input.base, self.input.multilevel, self.registers,
            )
        )
        for mutate in (
            lambda item: item.update({"levelCount": 1}),
            lambda item: item.update({"habitable": True}),
            lambda item: item.update({"nonHabitable": False}),
            lambda item: item.update({"constructionBlocked": False}),
            lambda item: item["verticalTransportEnergy"].update({
                "estimateStatus": "UNKNOWN",
                "modeledElectricEnergyPerLevel_kWh": 4,
                "modeledOnlyTotal_kWh": 12,
            }),
        ):
            tampered = copy.deepcopy(export)
            mutate(tampered)
            with self.assertRaises(jsonschema.ValidationError):
                validator.validate(tampered)

    def test_multilevel_cli_is_opt_in_and_deterministic(self):
        default_output = self.temp_path / "default"
        environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        subprocess.run(
            [sys.executable, "-m", "open_construction_equipment", "bunker",
             "--output-dir", str(default_output)],
            capture_output=True, text=True, cwd=ROOT, env=environment, check=True,
        )
        self.assertFalse((default_output / "construction-resources-multilevel.json").exists())
        default_bytes = tuple(
            (default_output / name).read_bytes()
            for name in ("result.json", "construction-energy.json", "component-manifest.json",
                         "construction-resources.json", "schedule.svg")
        )

        outputs = []
        for name in ("multi-a", "multi-b"):
            output = self.temp_path / name
            subprocess.run(
                [sys.executable, "-m", "open_construction_equipment", "bunker", "--multilevel",
                 "--output-dir", str(output)],
                capture_output=True, text=True, cwd=ROOT, env=environment, check=True,
            )
            outputs.append((
                (output / "construction-resources-multilevel.json").read_bytes(),
                tuple(
                    (output / artifact).read_bytes()
                    for artifact in ("result.json", "construction-energy.json",
                                     "component-manifest.json", "construction-resources.json",
                                     "schedule.svg")
                ),
            ))
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[0][1], default_bytes)
        export = json.loads(outputs[0][0])
        self.assertEqual(export["exportId"], "BUNKER-01-CONSTRUCTION-RESOURCES-MULTILEVEL")
        self.assertEqual(export["levelCount"], 3)
        self.assertIs(export["habitable"], False)
        self.assertIs(export["constructionBlocked"], True)
        self.assertEqual(len(export["quantities"]["multilevel"]["levels"]), 3)


if __name__ == "__main__":
    unittest.main()

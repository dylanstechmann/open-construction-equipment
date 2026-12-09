# SPDX-License-Identifier: Apache-2.0
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from open_construction_equipment.config import ConfigError, load_mission_config, load_simulation_config
from open_construction_equipment.validation import repository_root

ROOT = repository_root()


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.simulation = json.loads((ROOT / "configs/ctl01.simulation.json").read_text(encoding="utf-8"))
        self.mission = json.loads((ROOT / "examples/missions/synthetic-yard.json").read_text(encoding="utf-8"))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def write(self, data, mission=False):
        path = Path(self.temp.name) / ("mission.json" if mission else "config.json")
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_default_inputs_are_strictly_loaded(self):
        config = load_simulation_config(self.write(self.simulation))
        self.assertEqual(config.machine.mass_kg, 2200.0)
        self.assertAlmostEqual(config.limits.max_manual_speed_mps, 6 / 3.6)
        mission = load_mission_config(self.write(self.mission, True))
        self.assertEqual(len(mission.obstacles), 2)

    def test_unknown_and_missing_fields_are_rejected(self):
        self.simulation["machine"]["surprise"] = 1
        with self.assertRaisesRegex(ConfigError, "unknown fields"):
            load_simulation_config(self.write(self.simulation))
        self.simulation = json.loads((ROOT / "configs/ctl01.simulation.json").read_text())
        del self.simulation["control"]["period_s"]
        with self.assertRaisesRegex(ConfigError, "missing fields"):
            load_simulation_config(self.write(self.simulation))

    def test_nonfinite_boolean_and_negative_numbers_are_rejected(self):
        for value in (float("nan"), float("inf"), -1, True):
            with self.subTest(value=value):
                data = copy.deepcopy(self.simulation)
                data["machine"]["width_m"] = value
                with self.assertRaises(ConfigError):
                    load_simulation_config(self.write(data))

    def test_out_of_float_range_json_integers_have_controlled_errors(self):
        for value in (10**400, -(10**400)):
            with self.subTest(value_sign="positive" if value > 0 else "negative"):
                self.simulation["machine"]["width_m"] = value
                with self.assertRaisesRegex(ConfigError, "finite number"):
                    load_simulation_config(self.write(self.simulation))
        self.mission["start"]["x_m"] = 10**400
        with self.assertRaisesRegex(ConfigError, "finite number"):
            load_mission_config(self.write(self.mission, mission=True))
        # A large integer within float range retains the prior accepted behavior.
        self.simulation = json.loads((ROOT / "configs/ctl01.simulation.json").read_text(encoding="utf-8"))
        self.simulation["machine"]["mass_kg"] = 10**300
        config = load_simulation_config(self.write(self.simulation))
        self.assertEqual(config.machine.mass_kg, float(10**300))

    def test_footprint_must_enclose_rectangle(self):
        self.simulation["machine"]["footprint_radius_m"] = 1.0
        with self.assertRaisesRegex(ConfigError, "must enclose"):
            load_simulation_config(self.write(self.simulation))

    def test_autonomy_cannot_exceed_manual_limit(self):
        self.simulation["limits"]["max_autonomy_speed_mps"] = 2.0
        with self.assertRaisesRegex(ConfigError, "cannot exceed"):
            load_simulation_config(self.write(self.simulation))

    def test_timeout_and_control_period_checks(self):
        self.simulation["control"]["heartbeat_timeout_s"] = 0.05
        with self.assertRaisesRegex(ConfigError, "at least one"):
            load_simulation_config(self.write(self.simulation))

    def test_simulation_only_cannot_be_disabled(self):
        self.simulation["simulationOnly"] = False
        with self.assertRaises(ConfigError):
            load_simulation_config(self.write(self.simulation))

    def test_mission_rejects_degenerate_and_outside_geometry(self):
        self.mission["geofence"] = [[0, 0], [1, 1], [2, 2]]
        with self.assertRaisesRegex(ConfigError, "non-zero area"):
            load_mission_config(self.write(self.mission, True))
        self.mission = json.loads((ROOT / "examples/missions/synthetic-yard.json").read_text())
        self.mission["goal"]["x_m"] = 100
        with self.assertRaisesRegex(ConfigError, "inside the geofence"):
            load_mission_config(self.write(self.mission, True))

    def test_duplicate_json_keys_are_rejected(self):
        path = Path(self.temp.name) / "duplicate.json"
        path.write_text('{"platform": "OCE-CTL-01", "platform": "other"}', encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "duplicate JSON key"):
            load_simulation_config(path)

    def test_self_intersecting_geofences_are_rejected(self):
        for fence in (
            [[0, 0], [4, 4], [0, 4], [4, 0]],
            [[0, 0], [4, 0], [0, 4], [4, 4], [0, 2]],
            [[0, 0], [4, 0], [4, 4], [1, 0], [0, 4]],
        ):
            with self.subTest(fence=fence):
                self.mission["geofence"] = fence
                with self.assertRaisesRegex(ConfigError, "non-self-intersecting"):
                    load_mission_config(self.write(self.mission, True))

    def test_valid_concave_geofence_is_accepted(self):
        self.mission["geofence"] = [[0, 0], [4, 0], [4, 4], [2, 2], [0, 4]]
        self.mission["obstacles"] = []
        self.mission["start"] = {"x_m": 1, "y_m": 1, "yaw_rad": 0}
        self.mission["goal"] = {"x_m": 3, "y_m": 1, "yaw_rad": 0}
        loaded = load_mission_config(self.write(self.mission, True))
        self.assertEqual(len(loaded.geofence), 5)

    def test_nonstandard_json_constants_are_rejected(self):
        for constant in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(constant=constant):
                path = Path(self.temp.name) / "constant.json"
                path.write_text('{"machine": {"width_m": ' + constant + '}}', encoding="utf-8")
                with self.assertRaisesRegex(ConfigError, "non-standard JSON"):
                    load_simulation_config(path)

    def test_optional_metadata_fields_reject_blank_or_non_string(self):
        for key in ("schemaVersion", "spdxLicenseIdentifier", "provenance", "valueStatus"):
            for bad_value in ("", "   ", 123, None):
                with self.subTest(kind="simulation", key=key, bad_value=bad_value):
                    changed = copy.deepcopy(self.simulation)
                    changed[key] = bad_value
                    with self.assertRaisesRegex(ConfigError, f"simulation\\.{key}"):
                        load_simulation_config(self.write(changed))

        for key in ("schemaVersion", "spdxLicenseIdentifier", "syntheticNotice"):
            for bad_value in ("", "   ", 123, None):
                with self.subTest(kind="mission", key=key, bad_value=bad_value):
                    changed = copy.deepcopy(self.mission)
                    changed[key] = bad_value
                    with self.assertRaisesRegex(ConfigError, f"mission\\.{key}"):
                        load_mission_config(self.write(changed, True))

    def test_malformed_json_has_clear_error(self):
        path = Path(self.temp.name) / "broken.json"
        path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ConfigError, "cannot load"):
            load_simulation_config(path)

    @unittest.skipUnless(importlib.util.find_spec("jsonschema"), "optional jsonschema is not installed")
    def test_simulation_config_and_mission_schemas_are_strict_draft_2020_12(self):
        import jsonschema

        sim_schema = json.loads((ROOT / "schemas/simulation-config.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(sim_schema)
        sim_validator = jsonschema.Draft202012Validator(sim_schema)
        sim_validator.validate(self.simulation)
        for mutate in (
            lambda v: v.update(unexpected=1),
            lambda v: v.update(provenance="   "),
            lambda v: v["limits"].update(max_tilt_deg=46),
            lambda v: v["control"].update(period_s=0.001),
        ):
            changed = copy.deepcopy(self.simulation)
            mutate(changed)
            self.assertFalse(sim_validator.is_valid(changed))

        mission_schema = json.loads((ROOT / "schemas/mission.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(mission_schema)
        mission_validator = jsonschema.Draft202012Validator(mission_schema)
        mission_validator.validate(self.mission)
        for mutate in (
            lambda v: v.update(unexpected=True),
            lambda v: v.update(name=" \t"),
            lambda v: v.update(syntheticNotice="   "),
            lambda v: v["obstacles"][0].update(id="  "),
            lambda v: v.update(grid_resolution_m=0.01),
            lambda v: v.update(grid_resolution_m=10.5),
            lambda v: v.update(safety_margin_m=11.0),
            lambda v: v.update(max_duration_s=0.1),
            lambda v: v.update(max_duration_s=86401.0),
        ):
            changed = copy.deepcopy(self.mission)
            mutate(changed)
            self.assertFalse(mission_validator.is_valid(changed))


if __name__ == "__main__":
    unittest.main()

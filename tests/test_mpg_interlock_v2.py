# SPDX-License-Identifier: Apache-2.0
"""Unit tests & Python <-> C++17 parity suite for AN-MPG-018A Interlock v2."""

from __future__ import annotations

import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.explorer import _parse_mpg_svg_elements
from open_construction_equipment.mpg_electrical import (
    MPG_ELECTRICAL_INPUT_REL,
    load_mpg_electrical_input,
)
import open_construction_equipment.mpg_interlock_v2 as mpg_iv2
from open_construction_equipment.mpg_interlock_v2 import (
    MPG_INTERLOCK_V2_DRAWING_FILE,
    MPG_INTERLOCK_V2_SCHEMA,
    InterlockReasonV2,
    InterlockV2Config,
    MpgInterlockSupervisorV2,
    build_hil_scenario_specs,
    calculate_mpg_interlock_v2,
    export_mpg_interlock_v2,
    mpg_interlock_v2_result_json,
    render_mpg_interlock_v2_drawing,
)
from open_construction_equipment.mpg_mechanics import load_mpg_mechanics_input
from open_construction_equipment.mpg_sim import MoveKind, PlannedMove, VehicleSpec
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
)

ROOT = Path(__file__).resolve().parents[1]
MPG_INPUT = ROOT / "examples/analysis/synthetic-mpg001.json"
MPG_ELEC_INPUT = ROOT / MPG_ELECTRICAL_INPUT_REL
SCHEMA_PATH = ROOT / "schemas/mpg-interlock-v2-result.schema.json"
PARITY_DRIVER_V2_SRC = ROOT / "firmware/mpg01/parity_driver_v2.cpp"

_CXX_FLAGS = (
    "-std=c++17",
    "-Wall",
    "-Wextra",
    "-Wpedantic",
    "-Werror",
    "-Wconversion",
    "-Wsign-conversion",
)
_FAULT_KEYS = (
    "estop_active",
    "light_curtain_breached",
    "latch_fault",
    "hydraulic_pressure_drop",
    "limit_switch_fault",
    "slack_chain_fault",
)


def _fmt_double(val: float) -> str:
    if math.isnan(val):
        return "nan"
    if math.isinf(val):
        return "inf" if val > 0 else "-inf"
    return repr(float(val))


def _flags6(flags: dict[str, bool]) -> str:
    return "".join("1" if flags.get(k, False) else "0" for k in _FAULT_KEYS)


def _fmt_py_decision(sup: MpgInterlockSupervisorV2, dec) -> str:
    reasons_csv = ",".join(dec.reasons)
    return (
        f"{dec.state.value} {1 if dec.permitted else 0} {reasons_csv} "
        f"{dec.required_arrest_drop_m:.6f} "
        f"{1 if sup.cooler_fan_command else 0} {1 if sup.fan_stall_derate else 0}"
    )


def _grid_bits(grid: tuple[tuple[str | None, ...], ...]) -> str:
    return "".join("1" if cell is not None else "0" for row in grid for cell in row)


def _csv_ints(vals) -> str:
    items = sorted(vals)
    return "-" if not items else ",".join(str(v) for v in items)


def _csv_cells(cells) -> str:
    items = sorted(cells)
    return "-" if not items else ",".join(f"{r}:{c}" for r, c in items)


class MpgInterlockV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mech_in = load_mpg_mechanics_input(MPG_INPUT)
        cls.elec_in = load_mpg_electrical_input(MPG_ELEC_INPUT)
        cls.result = calculate_mpg_interlock_v2(cls.mech_in, cls.elec_in)
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_epistemic_release_and_traceability_guardrails(self) -> None:
        r = self.result
        self.assertEqual(r["schema"], MPG_INTERLOCK_V2_SCHEMA)
        self.assertEqual(r["analysisId"], "AN-MPG-018A")
        self.assertEqual(r["platform"], "OCE-MPG-01")
        self.assertEqual(r["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(r["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(r["reviewStatus"], "UNREVIEWED")
        self.assertIs(r["physicalValidationPerformed"], False)
        self.assertIs(r["fabricationRelease"], False)
        self.assertIs(r["commercialDistributionInScope"], False)
        self.assertIs(r["externalToolExecutionPerformed"], False)
        self.assertIs(r["safetyRated"], False)
        self.assertEqual(r["certificationStatus"], "NOT_CERTIFIED_PL_SIL_TBD")
        self.assertEqual(r["v2SetpointStatus"], "TBD")
        self.assertEqual(r["drawingFiles"], [MPG_INTERLOCK_V2_DRAWING_FILE])
        for tid in (
            "DI-MPG-SAF-001",
            "DI-MPG-HYD-002",
            "IF-MPG-SAF-001",
            "IF-MPG-SAF-002",
            "IF-MPG-DAT-001",
            "SR-MPG-001",
            "SR-MPG-004",
            "SR-MPG-010",
            "SR-MPG-012",
        ):
            self.assertIn(tid, r["traceIds"])

    def test_invariants_hil_scenarios_and_threshold_drift_fail_closed(self) -> None:
        sm = self.result["summary"]
        self.assertIs(sm["allThresholdsMatchUpstream"], True)
        self.assertEqual(sm["upstreamParametersVerified"], 7)
        self.assertEqual(sm["v1InvariantsPassed"], 7)
        self.assertEqual(sm["v1CounterexamplesFound"], 0)
        self.assertEqual(sm["v2InvariantsPassed"], 7)
        self.assertEqual(sm["v2CounterexamplesFound"], 0)
        self.assertEqual(sm["totalInvariantsPassed"], 14)
        self.assertEqual(sm["totalCounterexamplesFound"], 0)
        self.assertEqual(sm["hilScenariosPassed"], 13)
        self.assertIs(sm["allHilScenariosMatched"], True)
        self.assertEqual(sm["v1ReasonCodesCount"], 17)
        self.assertEqual(sm["v2AddedReasonCodesCount"], 8)
        self.assertEqual(sm["totalReasonCodesCount"], 25)
        self.assertEqual(len(InterlockReasonV2), 8)

        # Monkeypatching any synced constant must fail closed with ConfigError
        with mock.patch.object(mpg_iv2, "CYLINDER_SKEW_TRIP_MM", 15.0):
            with self.assertRaisesRegex(ConfigError, "cylinder_skew_trip_mm"):
                calculate_mpg_interlock_v2(self.mech_in, self.elec_in)
        with mock.patch.object(mpg_iv2, "SENSOR_DISCORDANCE_WINDOW_MS", 50.0):
            with self.assertRaisesRegex(ConfigError, "sensor_discordance_window_ms"):
                calculate_mpg_interlock_v2(self.mech_in, self.elec_in)

    def test_determinism_strict_schema_csp_svg_and_symlink_safety(self) -> None:
        _assert_no_open_schema_objects(self.schema, SCHEMA_PATH.name)
        _validate_against_local_schema(self.result, self.schema, self.schema.get("$defs", {}), "AN-MPG-018A")

        txt1 = mpg_interlock_v2_result_json(self.result)
        txt2 = mpg_interlock_v2_result_json(calculate_mpg_interlock_v2(self.mech_in, self.elec_in))
        self.assertEqual(txt1, txt2)
        self.assertTrue(txt1.isascii())

        svg_s = render_mpg_interlock_v2_drawing(self.result, standalone=True)
        svg_e = render_mpg_interlock_v2_drawing(self.result, standalone=False)
        self.assertTrue(svg_s.isascii() and svg_e.isascii())
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', svg_s)
        self.assertNotIn("http://", svg_e)
        self.assertNotIn("https://", svg_e)
        ET.fromstring(svg_s)
        elems = _parse_mpg_svg_elements(svg_e)
        self.assertGreaterEqual(len(elems), 150)

        with self.assertRaises(ConfigError):
            calculate_mpg_interlock_v2("bad-mech", self.elec_in)  # type: ignore[arg-type]
        with self.assertRaises(ConfigError):
            calculate_mpg_interlock_v2(self.mech_in, "bad-elec")  # type: ignore[arg-type]

        with tempfile.TemporaryDirectory(prefix="oce-mpg18-") as d:
            out_dir = Path(d) / "out"
            exported = export_mpg_interlock_v2(self.mech_in, self.elec_in, out_dir)
            self.assertEqual(exported["analysisId"], "AN-MPG-018A")
            self.assertTrue((out_dir / "result.json").is_file())
            self.assertTrue((out_dir / MPG_INTERLOCK_V2_DRAWING_FILE).is_file())
            sym = Path(d) / "sym_out"
            sym.symlink_to(out_dir)
            with self.assertRaises(ConfigError):
                export_mpg_interlock_v2(self.mech_in, self.elec_in, sym)

    def test_optional_jsonschema_validates_result(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        jsonschema.Draft202012Validator.check_schema(self.schema)
        jsonschema.Draft202012Validator(self.schema).validate(self.result)

    def test_python_and_cpp17_v2_hil_and_2000_random_vector_parity(self) -> None:
        compiler = shutil.which("g++")
        if compiler is None:
            self.skipTest("g++ compiler unavailable for C++17 v2 parity test")
        self.assertTrue(PARITY_DRIVER_V2_SRC.is_file(), "firmware/mpg01/parity_driver_v2.cpp missing")

        with tempfile.TemporaryDirectory(prefix="oce-v2-parity-") as tmp:
            binary = Path(tmp) / "mpg01_parity_driver_v2"
            subprocess.run(
                [compiler, *_CXX_FLAGS, str(PARITY_DRIVER_V2_SRC), "-o", str(binary)],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )

            commands: list[str] = []
            expected_lines: list[str] = []

            # Part A: Replay all 13 deterministic HIL scenarios line-for-line
            cfg_2l = mpg_iv2._default_2l3b_cfg()
            cfg_4l = mpg_iv2._default_4l2b_cfg()
            for spec in build_hil_scenario_specs():
                preset = spec["configPreset"]
                if preset == "2L3B_HYD_VG46":
                    cfg, oil_grade = cfg_2l, "ISO_VG46"
                elif preset == "2L3B_HYD_HVLP32":
                    cfg, oil_grade = cfg_2l, "HVLP_VG32"
                else:
                    cfg, oil_grade = cfg_4l, "ISO_VG46"
                sup = MpgInterlockSupervisorV2(cfg, InterlockV2Config(oil_grade=oil_grade))  # type: ignore[arg-type]
                commands.append(
                    f"CONFIG {cfg.levels} {cfg.bays} {_csv_ints(cfg.horizontal_slide_levels)} "
                    f"{cfg.drive_architecture} {oil_grade}"
                )
                expected_lines.append("CONFIG_OK")
                for st in spec["steps"]:
                    op = st["op"]
                    if op == "ARM":
                        m_act = bool(st["motion_command_active"])
                        dec = sup.arm(motion_command_active=m_act)
                        commands.append(f"ARM {1 if m_act else 0}")
                        expected_lines.append(_fmt_py_decision(sup, dec))
                    elif op == "RESET":
                        rb = bool(st.get("rear_bumper_contact", False))
                        m_act = bool(st.get("motion_command_active", False))
                        dec = sup.reset(motion_command_active=m_act, rear_bumper_contact=rb)
                        commands.append(f"RESET 000000 - 0.0 {1 if rb else 0} {1 if m_act else 0}")
                        expected_lines.append(_fmt_py_decision(sup, dec))
                    elif op == "MOVE":
                        kw = st["kwargs"]
                        fa = {k: bool(kw.get(k, False)) for k in _FAULT_KEYS}
                        ch_b_raw = kw.get("channel_b")
                        if ch_b_raw is None:
                            ch_b_tok = "-"
                        else:
                            fb = {k: (bool(ch_b_raw[k]) if k in ch_b_raw else fa[k]) for k in _FAULT_KEYS}
                            ch_b_tok = _flags6(fb)
                        mv: PlannedMove = st["move"]
                        dec = sup.evaluate_move(
                            grid=st["grid"],
                            move=mv,
                            oil_temp_c=float(st["oil_temp_c"]),
                            active_lift_bays=int(st["active_lift_bays"]),
                            active_hpu_power_w=float(st["active_hpu_power_w"]),
                            requested_move_hpu_power_w=float(st["requested_move_hpu_power_w"]),
                            scan_dt_ms=float(st["scan_dt_ms"]),
                            **kw,
                        )
                        commands.append(
                            f"MOVE {mv.move_kind.value} {mv.from_cell[0]} {mv.from_cell[1]} "
                            f"{mv.to_cell[0]} {mv.to_cell[1]} {_grid_bits(st['grid'])} "
                            f"{_fmt_double(st['oil_temp_c'])} {int(st['active_lift_bays'])} "
                            f"{_fmt_double(st['active_hpu_power_w'])} {_fmt_double(st['requested_move_hpu_power_w'])} "
                            f"{_flags6(fa)} {ch_b_tok} {_csv_ints(kw.get('active_vertical_bays') or ())} "
                            f"{_fmt_double(st['scan_dt_ms'])} {_fmt_double(kw.get('cylinder_skew_mm', 0.0))} "
                            f"{1 if kw.get('rear_bumper_contact', False) else 0} "
                            f"{_csv_ints(kw.get('quarantined_bays', frozenset()))} "
                            f"{_csv_cells(kw.get('ev_dock_energized_cells', frozenset()))} "
                            f"{1 if kw.get('on_backup_power', False) else 0} "
                            f"{_fmt_double(kw.get('backup_inverter_rating_w', 0.0))} "
                            f"{1 if kw.get('cooler_fan_tach_ok', True) else 0}"
                        )
                        expected_lines.append(_fmt_py_decision(sup, dec))

            # Part B: 2,000 seeded random mixed command lines across 2L3B hyd & 4L2B chain configs
            rng = random.Random(2029)
            configs = (
                (cfg_2l, "ISO_VG46"),
                (cfg_2l, "HVLP_VG32"),
                (cfg_4l, "ISO_VG46"),
            )
            move_kinds = (MoveKind.SHUTTLE_LEFT, MoveKind.SHUTTLE_RIGHT, MoveKind.LIFT_UP, MoveKind.LIFT_DOWN)
            per_cfg = (800, 600, 600)
            for (cfg, oil_grade), count in zip(configs, per_cfg, strict=True):
                sup = MpgInterlockSupervisorV2(cfg, InterlockV2Config(oil_grade=oil_grade))  # type: ignore[arg-type]
                commands.append(
                    f"CONFIG {cfg.levels} {cfg.bays} {_csv_ints(cfg.horizontal_slide_levels)} "
                    f"{cfg.drive_architecture} {oil_grade}"
                )
                expected_lines.append("CONFIG_OK")
                for _ in range(count):
                    roll = rng.random()
                    if roll < 0.14:
                        m_act = rng.random() < 0.25
                        dec = sup.arm(motion_command_active=m_act)
                        commands.append(f"ARM {1 if m_act else 0}")
                        expected_lines.append(_fmt_py_decision(sup, dec))
                    elif roll < 0.30:
                        fa = {k: (rng.random() < 0.08) for k in _FAULT_KEYS}
                        use_b = rng.random() < 0.5
                        fb = {k: (fa[k] if rng.random() < 0.85 else (not fa[k])) for k in _FAULT_KEYS} if use_b else None
                        skew = rng.choice([0.0, 12.5, 25.0, -26.0, float("nan")]) if rng.random() < 0.18 else 0.0
                        rb = rng.random() < 0.10
                        m_act = rng.random() < 0.20
                        dec = sup.reset(
                            **fa,
                            motion_command_active=m_act,
                            channel_b=fb,
                            cylinder_skew_mm=skew,
                            rear_bumper_contact=rb,
                        )
                        ch_b_tok = "-" if fb is None else _flags6(fb)
                        commands.append(
                            f"RESET {_flags6(fa)} {ch_b_tok} {_fmt_double(skew)} "
                            f"{1 if rb else 0} {1 if m_act else 0}"
                        )
                        expected_lines.append(_fmt_py_decision(sup, dec))
                    elif roll < 0.36:
                        m = rng.choice([1500.0, 2200.0, 2201.0, 0.0, float("nan")])
                        l_m = rng.choice([4.5, 4.9, 5.1])
                        w_m = rng.choice([1.9, 2.05, 2.2])
                        h_m = rng.choice([1.6, 1.85, 2.0])
                        dec = sup.check_vehicle_envelope(VehicleSpec("V", m, l_m, w_m, h_m))
                        commands.append(
                            f"ENV {_fmt_double(m)} {_fmt_double(l_m)} {_fmt_double(w_m)} {_fmt_double(h_m)}"
                        )
                        expected_lines.append(_fmt_py_decision(sup, dec))
                    else:
                        # Build a grid (mostly legal moves + occasional illegal geometry)
                        grid = tuple(
                            tuple(("P" if rng.random() < 0.65 else None) for _ in range(cfg.bays))
                            for _ in range(cfg.levels)
                        )
                        mk = rng.choice(move_kinds)
                        fl = rng.randrange(cfg.levels)
                        fb_bay = rng.randrange(cfg.bays)
                        if rng.random() < 0.75:
                            # Bias toward legal move geometry so v2 non-latching gates get heavily exercised
                            if mk is MoveKind.SHUTTLE_LEFT and fb_bay > 0:
                                tl, tb = fl, fb_bay - 1
                            elif mk is MoveKind.SHUTTLE_RIGHT and fb_bay + 1 < cfg.bays:
                                tl, tb = fl, fb_bay + 1
                            elif mk is MoveKind.LIFT_UP and fl + 1 < cfg.levels:
                                tl, tb = fl + 1, fb_bay
                            elif mk is MoveKind.LIFT_DOWN and fl > 0:
                                tl, tb = fl - 1, fb_bay
                            else:
                                tl, tb = fl, fb_bay
                            # Ensure src occupied and dst empty for legal-bias moves
                            rows = [list(r) for r in grid]
                            if (fl, fb_bay) != (tl, tb):
                                rows[fl][fb_bay] = "P"
                                rows[tl][tb] = None
                            grid = tuple(tuple(r) for r in rows)
                        else:
                            tl = rng.randrange(cfg.levels)
                            tb = rng.randrange(cfg.bays)

                        mv = PlannedMove("P", mk, (fl, fb_bay), (tl, tb), 20.0)
                        oil_c = rng.choice([-20.0, -16.45, -13.45, -4.47, -4.46, -1.46, 25.0, 50.0, 55.0, 56.0, 60.0, 61.0, 65.0, float("nan")])
                        act_bays = rng.choice([0, 0, 0, 1])
                        act_w = rng.choice([0.0, 0.0, 2000.0])
                        req_w = rng.choice([1200.0, 3750.0, 5000.0, 10000.0, 11360.0])
                        fa = {k: (rng.random() < 0.05) for k in _FAULT_KEYS}
                        use_b = rng.random() < 0.55
                        fb_map = {k: (fa[k] if rng.random() < 0.85 else (not fa[k])) for k in _FAULT_KEYS} if use_b else None
                        av_bays = {rng.randrange(cfg.bays)} if rng.random() < 0.10 else set()
                        dt_ms = rng.choice([10.0, 10.0, 20.0, 500.0, 0.0, 1500.0])
                        skew_mm = rng.choice([0.0, 0.0, 12.0, 24.99, 25.0, -25.0, 30.0, float("nan")])
                        rb = rng.random() < 0.06
                        q_bays = frozenset({rng.randrange(cfg.bays)}) if rng.random() < 0.15 else frozenset()
                        ev_cells = frozenset({(fl, fb_bay)}) if rng.random() < 0.15 else frozenset()
                        on_bk = rng.random() < 0.25
                        bk_w = rng.choice([5000.0, 18000.0, 0.0]) if on_bk else 0.0
                        tach = rng.random() < 0.70

                        dec = sup.evaluate_move(
                            grid=grid,
                            move=mv,
                            oil_temp_c=oil_c,
                            active_lift_bays=act_bays,
                            active_hpu_power_w=act_w,
                            requested_move_hpu_power_w=req_w,
                            **fa,
                            active_vertical_bays=av_bays or None,
                            scan_dt_ms=dt_ms,
                            channel_b=fb_map,
                            cylinder_skew_mm=skew_mm,
                            rear_bumper_contact=rb,
                            quarantined_bays=q_bays,
                            ev_dock_energized_cells=ev_cells,
                            on_backup_power=on_bk,
                            backup_inverter_rating_w=bk_w,
                            cooler_fan_tach_ok=tach,
                        )
                        ch_b_tok = "-" if fb_map is None else _flags6(fb_map)
                        commands.append(
                            f"MOVE {mk.value} {fl} {fb_bay} {tl} {tb} {_grid_bits(grid)} "
                            f"{_fmt_double(oil_c)} {act_bays} {_fmt_double(act_w)} {_fmt_double(req_w)} "
                            f"{_flags6(fa)} {ch_b_tok} {_csv_ints(av_bays)} "
                            f"{_fmt_double(dt_ms)} {_fmt_double(skew_mm)} {1 if rb else 0} "
                            f"{_csv_ints(q_bays)} {_csv_cells(ev_cells)} {1 if on_bk else 0} "
                            f"{_fmt_double(bk_w)} {1 if tach else 0}"
                        )
                        expected_lines.append(_fmt_py_decision(sup, dec))

            proc = subprocess.run(
                [str(binary)],
                input="\n".join(commands) + "\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            cpp_lines = proc.stdout.splitlines()
            self.assertEqual(len(cpp_lines), len(expected_lines))
            for idx, (py_line, cpp_line) in enumerate(zip(expected_lines, cpp_lines, strict=True)):
                if py_line != cpp_line:
                    self.fail(
                        f"Python/C++17 v2 parity mismatch at line {idx} (cmd={commands[idx]}):\n"
                        f"  Python: {py_line}\n  C++17 : {cpp_line}"
                    )

            # Malformed parity_driver_v2 inputs must fail closed with exit 2
            for bad_input in (
                "ARM 0\n",
                "CONFIG 2 3 0 hyd_2to1 BAD_OIL\n",
                "CONFIG 2 3 0 hyd_2to1 ISO_VG46\nRESET 00000 - 0.0 0 0\n",
                "CONFIG 2 3 0 hyd_2to1 ISO_VG46\nUNKNOWN_CMD 1\n",
            ):
                bad_proc = subprocess.run(
                    [str(binary)],
                    input=bad_input,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(bad_proc.returncode, 2, f"expected exit 2 for {bad_input!r}")


if __name__ == "__main__":
    unittest.main()

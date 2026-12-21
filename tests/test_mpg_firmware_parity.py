# SPDX-License-Identifier: Apache-2.0
"""Cross-language parity tests between Python MpgInterlockSupervisor and C++17 firmware/mpg01/."""

from __future__ import annotations

import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment.mpg_sim import (
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    InterlockReason,
    MoveKind,
    MpgInterlockSupervisor,
    MpgSupervisorState,
    PlannedMove,
    VehicleSpec,
    load_mpg_sim_input,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CXX = os.environ.get("CXX", "g++")
PARITY_DRIVER_SRC = REPO_ROOT / "firmware/mpg01/parity_driver.cpp"
RUN_HOST_TESTS = REPO_ROOT / "firmware/mpg01/run_host_tests.py"


def _fmt_float(value: float) -> str:
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    return repr(float(value))


def _grid_to_bits(grid: tuple[tuple[str | None, ...], ...]) -> str:
    return "".join("1" if cell is not None else "0" for row in grid for cell in row)


def _drive_shared_vectors(
    cfg_cmd: str,
    cfg,
    steps: list[tuple[str, dict]],
    binary: Path,
) -> list[tuple[tuple, tuple]]:
    """Run identical command vectors through Python and compiled C++17 binary."""
    sup = MpgInterlockSupervisor(cfg)
    py_results: list[tuple[str, bool, tuple[str, ...], float]] = []
    lines = [cfg_cmd]

    for kind, payload in steps:
        if kind == "ARM":
            motion = bool(payload["motion"])
            d = sup.arm(motion_command_active=motion)
            lines.append(f"ARM {1 if motion else 0}")
        elif kind == "RESET":
            d = sup.reset(
                estop_active=payload.get("estop", False),
                light_curtain_breached=payload.get("curtain", False),
                latch_fault=payload.get("latch", False),
                hydraulic_pressure_drop=payload.get("hyd_drop", False),
                limit_switch_fault=payload.get("limit", False),
                slack_chain_fault=payload.get("slack", False),
                motion_command_active=payload.get("motion", False),
            )
            flags = [
                1 if payload.get(k, False) else 0
                for k in ("estop", "curtain", "latch", "hyd_drop", "limit", "slack", "motion")
            ]
            lines.append("RESET " + " ".join(str(x) for x in flags))
        elif kind == "ENVELOPE":
            v = VehicleSpec(
                vehicle_id="V_TEST",
                mass_kg=payload["mass"],
                length_m=payload["length"],
                width_m=payload["width"],
                height_m=payload["height"],
            )
            d = sup.check_vehicle_envelope(v)
            lines.append(
                "ENVELOPE "
                + " ".join(_fmt_float(x) for x in (v.mass_kg, v.length_m, v.width_m, v.height_m))
            )
        elif kind == "MOVE":
            grid = payload["grid"]
            mk: MoveKind = payload["move_kind"]
            sr, sc = payload["from_cell"]
            dr, dc = payload["to_cell"]
            move = PlannedMove("P_TEST", mk, (sr, sc), (dr, dc), 10.0)
            active_v = payload.get("active_vertical_bays", set())
            d = sup.evaluate_move(
                grid=grid,
                move=move,
                oil_temp_c=payload.get("oil_temp_c", 30.0),
                active_lift_bays=payload.get("active_lift_bays", 0),
                active_hpu_power_w=payload.get("active_hpu_power_w", 0.0),
                requested_move_hpu_power_w=payload.get("requested_move_hpu_power_w", 0.0),
                estop_active=payload.get("estop", False),
                light_curtain_breached=payload.get("curtain", False),
                latch_fault=payload.get("latch", False),
                hydraulic_pressure_drop=payload.get("hyd_drop", False),
                limit_switch_fault=payload.get("limit", False),
                slack_chain_fault=payload.get("slack", False),
                active_vertical_bays=active_v if active_v else None,
            )
            flags = [
                1 if payload.get(k, False) else 0
                for k in ("estop", "curtain", "latch", "hyd_drop", "limit", "slack")
            ]
            vbays = ",".join(str(b) for b in sorted(active_v)) if active_v else "-"
            lines.append(
                " ".join([
                    "MOVE",
                    _grid_to_bits(grid),
                    mk.value,
                    str(sr),
                    str(sc),
                    str(dr),
                    str(dc),
                    _fmt_float(payload.get("oil_temp_c", 30.0)),
                    str(payload.get("active_lift_bays", 0)),
                    _fmt_float(payload.get("active_hpu_power_w", 0.0)),
                    _fmt_float(payload.get("requested_move_hpu_power_w", 0.0)),
                    *(str(x) for x in flags),
                    vbays,
                ])
            )
        else:
            raise AssertionError(f"unknown step kind: {kind}")

        py_results.append((d.state.value, bool(d.permitted), tuple(d.reasons), round(d.required_arrest_drop_m, 6)))

    proc = subprocess.run(
        [str(binary)],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    cpp_lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if len(cpp_lines) != len(py_results):
        raise AssertionError(f"C++ output count {len(cpp_lines)} != Python {len(py_results)}")

    pairs: list[tuple[tuple, tuple]] = []
    for py_res, raw in zip(py_results, cpp_lines):
        state_s, perm_s, reasons_s, drop_s = raw.split("|")
        cpp_res = (
            state_s,
            perm_s == "1",
            tuple(r for r in reasons_s.split(",") if r),
            round(float(drop_s), 6),
        )
        pairs.append((py_res, cpp_res))
    return pairs


class TestMpgFirmwareParity(unittest.TestCase):
    def test_python_supervisor_hardening_invariants(self) -> None:
        cfg = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL).config
        sup = MpgInterlockSupervisor(cfg)
        self.assertTrue(sup.arm(motion_command_active=False).permitted)

        # Non-finite or non-positive envelope fields must fail closed without altering state
        for bad_v in (
            VehicleSpec("V1", float("nan"), 4.5, 1.8, 1.5),
            VehicleSpec("V2", 1800.0, float("inf"), 1.8, 1.5),
            VehicleSpec("V3", 0.0, 4.5, 1.8, 1.5),
            VehicleSpec("V4", 1800.0, 4.5, -1.0, 1.5),
            VehicleSpec("V5", 1800.0, 4.5, 1.8, float("-inf")),
        ):
            dec = sup.check_vehicle_envelope(bad_v)
            self.assertEqual(dec.state, MpgSupervisorState.INHIBITED)
            self.assertFalse(dec.permitted)
            self.assertEqual(dec.reasons, (InterlockReason.VEHICLE_OVER_ENVELOPE.value,))
            self.assertEqual(sup.state, MpgSupervisorState.ARMED)

        grid = ((None, "P_G1", "P_G2"), ("P_U0", "P_U1", "P_U2"))

        # Empty source cell must latch MUTUAL_EXCLUSION_BLOCK
        bad_src = PlannedMove("P_GHOST", MoveKind.SHUTTLE_RIGHT, (0, 0), (0, 1), 10.0)
        d_src = sup.evaluate_move(
            grid=grid, move=bad_src, oil_temp_c=30.0, active_lift_bays=0,
            active_hpu_power_w=0.0, requested_move_hpu_power_w=0.0,
        )
        self.assertEqual(d_src.state, MpgSupervisorState.FAULT_LATCHED)
        self.assertFalse(d_src.permitted)
        self.assertIn(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value, d_src.reasons)

        # Second fault while already FAULT_LATCHED must preserve original latched cause
        d_second = sup.evaluate_move(
            grid=grid,
            move=PlannedMove("P_G1", MoveKind.SHUTTLE_LEFT, (0, 1), (0, 0), 10.0),
            oil_temp_c=30.0,
            active_lift_bays=0,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=0.0,
            slack_chain_fault=True,
        )
        self.assertEqual(d_second.state, MpgSupervisorState.FAULT_LATCHED)
        self.assertEqual(
            d_second.reasons,
            (InterlockReason.MUTUAL_EXCLUSION_BLOCK.value, InterlockReason.SLACK_CHAIN_FAULT.value),
        )

        # Clean reset + re-arm, then test wrong direction and non-finite telemetry
        self.assertTrue(sup.reset(motion_command_active=False).permitted)
        self.assertTrue(sup.arm(motion_command_active=False).permitted)
        d_dir = sup.evaluate_move(
            grid=grid,
            move=PlannedMove("P_G1", MoveKind.SHUTTLE_RIGHT, (0, 1), (0, 0), 10.0),
            oil_temp_c=30.0, active_lift_bays=0,
            active_hpu_power_w=0.0, requested_move_hpu_power_w=0.0,
        )
        self.assertEqual(d_dir.state, MpgSupervisorState.FAULT_LATCHED)
        self.assertEqual(d_dir.reasons, (InterlockReason.MUTUAL_EXCLUSION_BLOCK.value,))

        self.assertTrue(sup.reset(motion_command_active=False).permitted)
        self.assertTrue(sup.arm(motion_command_active=False).permitted)
        d_nan = sup.evaluate_move(
            grid=grid,
            move=PlannedMove("P_U0", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 20.0),
            oil_temp_c=float("nan"), active_lift_bays=0,
            active_hpu_power_w=0.0, requested_move_hpu_power_w=4000.0,
        )
        self.assertEqual(d_nan.state, MpgSupervisorState.FAULT_LATCHED)
        self.assertEqual(d_nan.reasons, (InterlockReason.LIMIT_SWITCH_FAULT.value,))

    def test_cpp17_host_test_runner_passes(self) -> None:
        self.assertTrue(RUN_HOST_TESTS.is_file(), "firmware/mpg01/run_host_tests.py missing")
        proc = subprocess.run(
            [sys.executable, str(RUN_HOST_TESTS)],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)

    def test_python_and_cpp17_shared_vector_parity_2l3b_and_4l2b(self) -> None:
        if shutil.which(CXX) is None:
            self.fail(f"C++17 compiler not found: {CXX}")
        self.assertTrue(PARITY_DRIVER_SRC.is_file(), "firmware/mpg01/parity_driver.cpp missing")

        with tempfile.TemporaryDirectory(prefix="mpg01-parity-") as tmp:
            binary = Path(tmp) / "mpg01_parity_driver"
            subprocess.run(
                [
                    CXX, "-std=c++17", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                    "-Wconversion", "-Wsign-conversion", str(PARITY_DRIVER_SRC), "-o", str(binary),
                ],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )

            # Vector Suite A: 2L x 3B hyd_2to1 canonical configuration (65 C / 60 C, 4.90 x 2.05 x 1.85 m)
            cfg_2l3b = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL).config
            cfg_a_cmd = (
                f"CONFIG {cfg_2l3b.levels} {cfg_2l3b.bays} "
                f"{','.join(str(x) for x in cfg_2l3b.horizontal_slide_levels)} "
                f"{cfg_2l3b.drive_architecture} "
                f"{cfg_2l3b.max_vehicle_mass_kg} {cfg_2l3b.max_vehicle_length_m} "
                f"{cfg_2l3b.max_vehicle_width_m} {cfg_2l3b.max_vehicle_height_m} "
                f"{cfg_2l3b.latch_free_drop_height_m} {cfg_2l3b.oil_temp_inhibit_c} "
                f"{cfg_2l3b.oil_temp_resume_c} {cfg_2l3b.max_concurrent_lift_bays} "
                f"{cfg_2l3b.hpu_nominal_rating_w}"
            )
            g0 = ((None, "P_G1", "P_G2"), ("P_U0", "P_U1", "P_U2"))
            g_open_upper = (("P_G1", "P_U1", "P_G2"), ("P_U0", None, "P_U2"))
            steps_a = [
                # Disabled & arm gating
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0)}),
                ("ARM", {"motion": True}),
                ("ARM", {"motion": False}),
                # Envelope checks: exact max, slightly over, zero, negative, NaN
                ("ENVELOPE", {"mass": 2200.0, "length": 4.90, "width": 2.05, "height": 1.85}),
                ("ENVELOPE", {"mass": 2200.1, "length": 4.90, "width": 2.05, "height": 1.85}),
                ("ENVELOPE", {"mass": 1800.0, "length": 4.91, "width": 2.05, "height": 1.85}),
                ("ENVELOPE", {"mass": 1800.0, "length": 4.50, "width": 2.06, "height": 1.85}),
                ("ENVELOPE", {"mass": 1800.0, "length": 4.50, "width": 1.90, "height": 1.86}),
                ("ENVELOPE", {"mass": 0.0, "length": 4.50, "width": 1.90, "height": 1.60}),
                ("ENVELOPE", {"mass": float("nan"), "length": 4.50, "width": 1.90, "height": 1.60}),
                ("ENVELOPE", {"mass": 1800.0, "length": -4.0, "width": 1.90, "height": 1.60}),
                # Nominal moves
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0)}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 40.0, "requested_move_hpu_power_w": 5500.0}),
                ("MOVE", {"grid": g_open_upper, "move_kind": MoveKind.LIFT_UP, "from_cell": (0, 1), "to_cell": (1, 1), "oil_temp_c": 40.0, "requested_move_hpu_power_w": 6500.0}),
                # HPU concurrent lift bay cap and power cap
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 40.0, "active_lift_bays": 1, "active_hpu_power_w": 4000.0, "requested_move_hpu_power_w": 4000.0}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 40.0, "active_lift_bays": 0, "active_hpu_power_w": 6000.0, "requested_move_hpu_power_w": 4001.0}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 40.0, "active_lift_bays": 0, "active_hpu_power_w": 5000.0, "requested_move_hpu_power_w": 5000.0}),
                # Thermal inhibit hysteresis (65.0 C inhibit / 60.0 C resume); horizontal shuttle stays permitted
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 64.9, "requested_move_hpu_power_w": 3000.0}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 65.0, "requested_move_hpu_power_w": 3000.0}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0), "oil_temp_c": 62.0}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 60.1, "requested_move_hpu_power_w": 3000.0}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 60.0, "requested_move_hpu_power_w": 3000.0}),
                # Hardware latching fault: hydraulic pressure drop -> required_arrest_drop_m = 0.015
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "hyd_drop": True}),
                # Zero auto-restart even when all inputs clear
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0)}),
                # Arm blocked while FAULT_LATCHED
                ("ARM", {"motion": False}),
                # Second latching fault preserves first cause
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0), "estop": True}),
                # Reset blocked while cause active and while motion active
                ("RESET", {"estop": True, "motion": False}),
                ("RESET", {"motion": True}),
                # Clean reset -> DISABLED, not ARMED
                ("RESET", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0)}),
                ("ARM", {"motion": False}),
                # Light curtain + latch + limit + slack chain combined ordering
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0), "curtain": True, "latch": True, "limit": True, "slack": True}),
                ("RESET", {"curtain": True, "latch": True, "hyd_drop": True, "limit": True, "slack": True, "motion": False}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                # Mutual exclusion cases: occupied destination, empty source, wrong direction, non-slide level, active vertical bay
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 1), "to_cell": (0, 1)}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_RIGHT, "from_cell": (0, 0), "to_cell": (0, 1)}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_RIGHT, "from_cell": (0, 1), "to_cell": (0, 0)}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g_open_upper, "move_kind": MoveKind.SHUTTLE_RIGHT, "from_cell": (1, 0), "to_cell": (1, 1)}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.SHUTTLE_LEFT, "from_cell": (0, 1), "to_cell": (0, 0), "active_vertical_bays": {0}}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                # Telemetry fail-closed: NaN oil temp, negative HPU power, negative lift bays
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": float("nan")}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "active_hpu_power_w": -1.0}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "active_lift_bays": -1}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                ("MOVE", {"grid": g0, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "requested_move_hpu_power_w": float("inf")}),
            ]
            self.assertGreaterEqual(len(steps_a), 50)
            pairs_a = _drive_shared_vectors(cfg_a_cmd, cfg_2l3b, steps_a, binary)
            for idx, (py_res, cpp_res) in enumerate(pairs_a):
                self.assertEqual(py_res, cpp_res, f"2L3B step {idx} ({steps_a[idx][0]}) diverged: py={py_res} cpp={cpp_res}")

            # Vector Suite B: 4L x 2B chain_hoist configuration
            cfg_4l2b = load_mpg_sim_input(REPO_ROOT / MPG_SIM_TOWER_4L2B_REL).config
            cfg_b_cmd = (
                f"CONFIG {cfg_4l2b.levels} {cfg_4l2b.bays} "
                f"{','.join(str(x) for x in cfg_4l2b.horizontal_slide_levels)} "
                f"{cfg_4l2b.drive_architecture} "
                f"{cfg_4l2b.max_vehicle_mass_kg} {cfg_4l2b.max_vehicle_length_m} "
                f"{cfg_4l2b.max_vehicle_width_m} {cfg_4l2b.max_vehicle_height_m} "
                f"{cfg_4l2b.latch_free_drop_height_m} {cfg_4l2b.oil_temp_inhibit_c} "
                f"{cfg_4l2b.oil_temp_resume_c} {cfg_4l2b.max_concurrent_lift_bays} "
                f"{cfg_4l2b.hpu_nominal_rating_w}"
            )
            g4 = (
                (None, "P01"),
                ("P10", "P11"),
                ("P20", "P21"),
                ("P30", "P31"),
            )
            g4_top_open = (
                ("P01", "P11"),
                ("P10", "P21"),
                ("P20", None),
                ("P30", "P31"),
            )
            steps_b = [
                ("ARM", {"motion": False}),
                # chain_hoist bypasses hydraulic thermal/HPU cap for valid finite inputs
                ("MOVE", {"grid": g4, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "oil_temp_c": 95.0, "active_lift_bays": 2, "active_hpu_power_w": 20000.0, "requested_move_hpu_power_w": 15000.0}),
                # Multi-level horizontal slide on level 2 (if level 2 is in horizontal_slide_levels)
                ("MOVE", {"grid": g4_top_open, "move_kind": MoveKind.SHUTTLE_RIGHT, "from_cell": (2, 0), "to_cell": (2, 1)}),
                # Invalid move out of bounds
                ("MOVE", {"grid": g4, "move_kind": MoveKind.LIFT_UP, "from_cell": (3, 0), "to_cell": (4, 0)}),
                ("RESET", {"motion": False}),
                ("ARM", {"motion": False}),
                # Slack chain fault on all-chain tower
                ("MOVE", {"grid": g4, "move_kind": MoveKind.LIFT_DOWN, "from_cell": (1, 0), "to_cell": (0, 0), "slack": True}),
                ("RESET", {"slack": True, "motion": False}),
                ("RESET", {"motion": False}),
            ]
            pairs_b = _drive_shared_vectors(cfg_b_cmd, cfg_4l2b, steps_b, binary)
            for idx, (py_res, cpp_res) in enumerate(pairs_b):
                self.assertEqual(py_res, cpp_res, f"4L2B step {idx} ({steps_b[idx][0]}) diverged: py={py_res} cpp={cpp_res}")

            # Malformed parity_driver input lines must fail closed with exit 2 (never silently coerce)
            for bad_script in (
                cfg_a_cmd + "\nARM\n",
                cfg_a_cmd + "\nARM 0 extra\n",
                cfg_a_cmd + "\nMOVE 011121 SHUTTLE_LEFT 0 1 0 0 30.0 0 0.0 0.0 0 0 0 0 0 0 -\n",
                cfg_a_cmd + "\nRESET 0 0 0\n",
            ):
                bad_proc = subprocess.run(
                    [str(binary)],
                    input=bad_script,
                    text=True,
                    capture_output=True,
                    check=False,
                    timeout=15,
                )
                self.assertEqual(bad_proc.returncode, 2, f"expected exit 2 for malformed script: {bad_script!r}")
                self.assertIn("ERROR:", bad_proc.stderr)


if __name__ == "__main__":
    unittest.main()

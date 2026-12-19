# SPDX-License-Identifier: Apache-2.0
"""Deterministic tests for OCE-MPG-01 puzzle sequencing, safety interlocks, thermal ODE & MuJoCo MJCF (AN-MPG-002A)."""

from __future__ import annotations

import copy
import csv
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment.config import ConfigError
from open_construction_equipment.mpg_sim import (
    MPG_SIM_DINING_RUSH_REL,
    MPG_SIM_TOWER_4L2B_REL,
    REASON_TRACE_MAP,
    FaultKind,
    InterlockReason,
    MoveKind,
    MpgInterlockSupervisor,
    MpgSupervisorState,
    PlannedMove,
    export_mpg_sim,
    generate_mpg_mujoco_xml,
    load_mpg_sim_input,
    mpg_sim_result_json,
    mpg_sim_svg,
    parse_mpg_sim_input,
    plan_puzzle_retrieval,
    run_mpg_simulation,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRE_OPTIONAL = os.environ.get("OCE_RUN_OPTIONAL_EXTERNAL_TESTS") == "1"


def _raw_dining_rush() -> dict:
    return json.loads((REPO_ROOT / MPG_SIM_DINING_RUSH_REL).read_text(encoding="utf-8"))


def _raw_tower_4l2b() -> dict:
    return json.loads((REPO_ROOT / MPG_SIM_TOWER_4L2B_REL).read_text(encoding="utf-8"))


class TestMpgSimCore(unittest.TestCase):
    def test_dining_rush_nominal_thermal_hpu_and_envelope_rejection(self) -> None:
        scenario = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        result = run_mpg_simulation(scenario)

        # Mandatory concept-only / unreviewed provenance invariants
        self.assertEqual(result["analysisId"], "AN-MPG-002A")
        self.assertEqual(result["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(result["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(result["reviewStatus"], "UNREVIEWED")
        self.assertFalse(result["physicalValidationPerformed"])
        self.assertFalse(result["fabricationRelease"])
        self.assertFalse(result["commercialDistributionInScope"])
        self.assertFalse(result["externalToolExecutionPerformed"])

        gs = result["gridSummary"]
        self.assertEqual(gs["levels"], 2)
        self.assertEqual(gs["bays"], 3)
        self.assertEqual(gs["capacityVehicles"], 5)
        self.assertEqual(gs["completedRequests"], 13)
        self.assertEqual(gs["haltedOrRejectedRequests"], 1)
        self.assertGreater(gs["totalMoves"], 10)

        # Overweight REQ_05 cleanly rejected at optical/load-cell gauge with zero pallet motion
        req5 = next(r for r in result["requests"] if r["requestId"] == "REQ_05")
        self.assertEqual(req5["status"], "REJECTED_OVER_ENVELOPE")
        self.assertEqual(req5["moveCount"], 0)

        # Sequential HPU power cap vs un-interlocked simultaneous 3-bay demand
        pt = result["powerAndThermal"]
        self.assertTrue(pt["hpuWithinNominalRating"])
        self.assertLess(pt["peakActiveHpuPower_W"], pt["hpuNominalRating_W"])
        self.assertGreater(pt["uninterlockedAllBaysPeakPower_W"], pt["hpuNominalRating_W"])
        self.assertTrue(pt["sequentialBayInterlockVerified"])

        # Lowering potential energy throttled across counterbalance valve dominates oil heat
        self.assertGreater(pt["hydraulicOilLoweringHeat_kJ"], 5.0 * pt["hydraulicOilLiftHeat_kJ"])

        # Exact closed-form ODE energy balance closure
        tb = pt["reservoirThermalBalance"]
        self.assertLess(tb["energyBalanceClosureError_J"], 1e-6)
        self.assertGreater(tb["peakOilTemp_C"], tb["initialOilTemp_C"])
        self.assertLess(tb["peakOilTemp_C"], scenario.config.oil_temp_inhibit_c)
        self.assertAlmostEqual(
            tb["totalOilHeatInput_kJ"],
            tb["oilThermalEnergyStored_kJ"] + tb["oilConvectiveHeatDissipated_kJ"],
            places=3,
        )

        # Zero safety violations
        si = result["safetyInterlockSummary"]
        self.assertEqual(si["mutualExclusionViolations"], 0)
        self.assertEqual(si["doubleOccupancyViolations"], 0)
        self.assertEqual(si["finalSupervisorState"], MpgSupervisorState.ARMED.value)

    def test_tower_4l2b_all_chain_optimal_sequencing(self) -> None:
        scenario = load_mpg_sim_input(REPO_ROOT / MPG_SIM_TOWER_4L2B_REL)
        result = run_mpg_simulation(scenario)
        gs = result["gridSummary"]
        self.assertEqual(gs["levels"], 4)
        self.assertEqual(gs["bays"], 2)
        self.assertEqual(gs["capacityVehicles"], 7)
        self.assertEqual(gs["completedRequests"], 6)
        self.assertEqual(gs["haltedOrRejectedRequests"], 0)
        self.assertGreater(gs["totalMoves"], 20)

        # Zero hydraulic oil volume / heat on all-chain tower
        pt = result["powerAndThermal"]
        self.assertEqual(pt["hydraulicOilLiftHeat_kJ"], 0.0)
        self.assertEqual(pt["hydraulicOilLoweringHeat_kJ"], 0.0)
        self.assertEqual(pt["reservoirThermalBalance"]["totalOilHeatInput_kJ"], 0.0)
        self.assertEqual(pt["reservoirThermalBalance"]["peakOilTemp_C"], scenario.config.ambient_temp_c)
        self.assertGreater(pt["electricMotorAirHeat_kJ"], 100.0)

        si = result["safetyInterlockSummary"]
        self.assertEqual(si["mutualExclusionViolations"], 0)
        self.assertEqual(si["doubleOccupancyViolations"], 0)

    def test_bfs_shortest_path_optimality_2l3b_all_stalls(self) -> None:
        scenario = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        cfg = scenario.config
        home_grid = (
            (None, "P_G1", "P_G2"),
            ("P_U0", "P_U1", "P_U2"),
        )
        expected_counts = {
            "P_G1": 0,
            "P_G2": 0,
            "P_U0": 1,
            "P_U1": 2,
            "P_U2": 3,
        }
        for pid, exp_len in expected_counts.items():
            chosen, moves = plan_puzzle_retrieval(home_grid, {pid}, cfg)
            self.assertEqual(chosen, pid)
            self.assertEqual(len(moves), exp_len, f"unexpected move count for {pid}")

        # Verify P_U1 retrieval matches DI-MPG-CYC-001 = 53.01 s (16.89 s shuttle + 24.12 s lift + 12.0 s latch)
        _, pu1_moves = plan_puzzle_retrieval(home_grid, {"P_U1"}, cfg)
        self.assertEqual(pu1_moves[0].move_kind, MoveKind.SHUTTLE_LEFT)
        self.assertEqual(pu1_moves[1].move_kind, MoveKind.LIFT_DOWN)
        total_est = sum(m.estimated_duration_s for m in pu1_moves)
        self.assertAlmostEqual(total_est, 53.01, places=2)

        # After P_U1 lowers into (0, 1), open cell is (1, 1); retrieving P_U2 must lift P_U1 back up first (3 moves)
        after_pu1 = (
            ("P_G1", "P_U1", "P_G2"),
            ("P_U0", None, "P_U2"),
        )
        _, pu2_moves = plan_puzzle_retrieval(after_pu1, {"P_U2"}, cfg)
        self.assertEqual(len(pu2_moves), 3)
        self.assertEqual([m.move_kind for m in pu2_moves], [MoveKind.LIFT_UP, MoveKind.SHUTTLE_LEFT, MoveKind.LIFT_DOWN])

    def test_all_seven_fault_injections_unrecovered_and_manual_reset(self) -> None:
        base = _raw_dining_rush()
        # Use a short 3-request slice so every fault kind triggers reliably on REQ_01
        base["requests"] = base["requests"][:3]

        for fkind in FaultKind:
            # Mode A: Unrecovered latching fault (manualResetAfterClear_s = None) -> zero auto-restart!
            doc_a = copy.deepcopy(base)
            doc_a["scenarioId"] = f"fault_unrec_{fkind.value}"
            doc_a["faultInjections"] = [
                {
                    "faultId": f"FLT_{fkind.name[:16]}",
                    "faultType": fkind.value,
                    "triggerRequestIndex": 0,
                    "triggerMoveIndex": 0,
                    "clearAfter_s": 20.0,
                    "manualResetAfterClear_s": None,
                    "note": f"Deterministic unrecovered {fkind.value} test.",
                }
            ]
            res_a = run_mpg_simulation(parse_mpg_sim_input(doc_a))
            self.assertEqual(len(res_a["faultResponses"]), 1)
            fr_a = res_a["faultResponses"][0]
            self.assertTrue(fr_a["motionHalted"])
            self.assertTrue(fr_a["autoRestartAttemptBlocked"])
            self.assertTrue(fr_a["nonZeroResetBlocked"])
            if fkind is FaultKind.HOSE_BURST:
                self.assertAlmostEqual(fr_a["arrestDropHeight_m"], 0.015, places=4)
                self.assertIn("SR-MPG-001", fr_a["linkedRequirements"])
                self.assertIn("SR-MPG-002", fr_a["linkedRequirements"])
            if fkind is FaultKind.ILLEGAL_DROP_COMMAND:
                self.assertIn(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value, fr_a["reasons"])
                self.assertIn("SR-MPG-003", fr_a["linkedRequirements"])
                self.assertIn("SR-MPG-007", fr_a["linkedRequirements"])
            if fkind is not FaultKind.VEHICLE_OVER_ENVELOPE:
                self.assertEqual(fr_a["safeStateEntered"], MpgSupervisorState.FAULT_LATCHED.value)
                self.assertIsNone(fr_a["recoveredAt_s"])
                self.assertEqual(res_a["safetyInterlockSummary"]["finalSupervisorState"], MpgSupervisorState.FAULT_LATCHED.value)
                # Subsequent queued requests MUST be aborted while safety latch remains unreset
                self.assertEqual(res_a["requests"][1]["status"], "ABORTED_SAFETY_LATCHED")
                self.assertEqual(res_a["requests"][2]["status"], "ABORTED_SAFETY_LATCHED")

            # Mode B: Deliberate manual reset after clear (proves both no-auto-restart AND controlled recovery)
            if fkind is not FaultKind.VEHICLE_OVER_ENVELOPE:
                doc_b = copy.deepcopy(base)
                doc_b["scenarioId"] = f"fault_rec_{fkind.value}"
                doc_b["faultInjections"] = [
                    {
                        "faultId": f"FLT_REC_{fkind.name[:12]}",
                        "faultType": fkind.value,
                        "triggerRequestIndex": 0,
                        "triggerMoveIndex": 0,
                        "clearAfter_s": 15.0,
                        "manualResetAfterClear_s": 10.0,
                        "note": f"Deterministic manual-reset recovery test for {fkind.value}.",
                    }
                ]
                res_b = run_mpg_simulation(parse_mpg_sim_input(doc_b))
                fr_b = res_b["faultResponses"][0]
                self.assertTrue(fr_b["autoRestartAttemptBlocked"])
                self.assertTrue(fr_b["nonZeroResetBlocked"])
                self.assertIsNotNone(fr_b["recoveredAt_s"])
                self.assertEqual(res_b["gridSummary"]["completedRequests"], 3)
                self.assertEqual(res_b["safetyInterlockSummary"]["finalSupervisorState"], MpgSupervisorState.ARMED.value)

    def test_thermal_overtemp_inhibit_and_cooling_hysteresis(self) -> None:
        doc = _raw_dining_rush()
        doc["scenarioId"] = "mpg01_thermal_inhibit_test"
        doc["systemConfig"]["initialOilTemp_C"] = 64.9
        doc["systemConfig"]["oilTempInhibit_C"] = 65.0
        doc["systemConfig"]["oilTempResume_C"] = 60.0
        doc["systemConfig"]["driverExchangeTime_s"] = 5.0
        doc["requests"] = doc["requests"][:4]
        for idx, req in enumerate(doc["requests"]):
            req["arrivalTime_s"] = float(idx * 20)
        res = run_mpg_simulation(parse_mpg_sim_input(doc))
        pt = res["powerAndThermal"]
        self.assertGreaterEqual(pt["thermalInhibitCount"], 1)
        self.assertGreater(pt["totalThermalCoolingWait_s"], 100.0)
        self.assertTrue(any(ev["eventType"] == "OIL_THERMAL_COOL_HOLD" for ev in res["timelineEvents"]))
        self.assertLess(pt["reservoirThermalBalance"]["energyBalanceClosureError_J"], 1e-6)
        self.assertEqual(res["gridSummary"]["completedRequests"], 4)

    def test_interlock_supervisor_direct_invariants(self) -> None:
        cfg = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL).config
        sup = MpgInterlockSupervisor(cfg)
        grid = ((None, "P_G1", "P_G2"), ("P_U0", "P_U1", "P_U2"))
        valid_shuttle = PlannedMove("P_G1", MoveKind.SHUTTLE_LEFT, (0, 1), (0, 0), 16.89)
        valid_down = PlannedMove("P_U0", MoveKind.LIFT_DOWN, (1, 0), (0, 0), 24.12)

        # Cannot arm with non-zero motion command
        self.assertFalse(sup.arm(motion_command_active=True).permitted)
        self.assertEqual(sup.state, MpgSupervisorState.DISABLED)

        # Refuses motion while DISABLED
        d0 = sup.evaluate_move(grid=grid, move=valid_shuttle, oil_temp_c=32.0, active_lift_bays=0, active_hpu_power_w=0.0, requested_move_hpu_power_w=0.0)
        self.assertFalse(d0.permitted)
        self.assertIn(InterlockReason.DISABLED.value, d0.reasons)

        # Arm cleanly
        self.assertTrue(sup.arm(motion_command_active=False).permitted)

        # HPU sequential bay cap rejects concurrent 2nd lifting bay
        d_hpu = sup.evaluate_move(grid=grid, move=valid_down, oil_temp_c=32.0, active_lift_bays=1, active_hpu_power_w=3500.0, requested_move_hpu_power_w=3500.0)
        self.assertFalse(d_hpu.permitted)
        self.assertIn(InterlockReason.HPU_POWER_CAP_DEFER.value, d_hpu.reasons)

        # Shuttle entering a bay with active vertical lift is blocked by mutual exclusion (SR-MPG-003)
        d_mex = sup.evaluate_move(
            grid=grid,
            move=valid_shuttle,
            oil_temp_c=32.0,
            active_lift_bays=1,
            active_hpu_power_w=0.0,
            requested_move_hpu_power_w=0.0,
            active_vertical_bays={0},
        )
        self.assertFalse(d_mex.permitted)
        self.assertEqual(d_mex.state, MpgSupervisorState.FAULT_LATCHED)
        self.assertIn(InterlockReason.MUTUAL_EXCLUSION_BLOCK.value, d_mex.reasons)

        # Reset while fault still active fails with RESET_CAUSE_ACTIVE
        r_active = sup.reset(estop_active=True, motion_command_active=False)
        self.assertFalse(r_active.permitted)
        self.assertIn(InterlockReason.RESET_CAUSE_ACTIVE.value, r_active.reasons)

        # Reset with non-zero motion command fails with RESET_REQUIRES_ZERO
        r_nz = sup.reset(motion_command_active=True)
        self.assertFalse(r_nz.permitted)
        self.assertIn(InterlockReason.RESET_REQUIRES_ZERO.value, r_nz.reasons)

        # Clean zero-command reset transitions to DISABLED (not auto-ARMED!)
        r_ok = sup.reset(motion_command_active=False)
        self.assertTrue(r_ok.permitted)
        self.assertEqual(sup.state, MpgSupervisorState.DISABLED)

    def test_strict_parser_rejections(self) -> None:
        base = _raw_dining_rush()

        # Unknown top-level key
        bad = copy.deepcopy(base)
        bad["unexpectedField"] = 123
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad)

        # False physical validation claim
        bad2 = copy.deepcopy(base)
        bad2["physicalValidationPerformed"] = True
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad2)

        # Commercial scope forbidden
        bad3 = copy.deepcopy(base)
        bad3["commercialDistributionInScope"] = True
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad3)

        # Boolean masquerading as integer
        bad4 = copy.deepcopy(base)
        bad4["systemConfig"]["levels"] = True
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad4)

        # Missing level 0 in horizontalSlideLevels
        bad5 = copy.deepcopy(base)
        bad5["systemConfig"]["horizontalSlideLevels"] = [1]
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad5)

        # Full grid with zero open transfer cells
        bad6 = copy.deepcopy(base)
        bad6["initialSlots"].append({"palletId": "P_EXTRA", "level": 0, "bay": 0, "vehicle": None})
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad6)

        # hyd_2to1 with 0 L fluid
        bad7 = copy.deepcopy(base)
        bad7["systemConfig"]["reservoirVolume_L"] = 0.0
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad7)

        # Non-monotonic arrivals
        bad8 = copy.deepcopy(base)
        bad8["requests"][1]["arrivalTime_s"] = 0.0
        bad8["requests"][0]["arrivalTime_s"] = 50.0
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad8)

        # Non-ASCII notice
        bad9 = copy.deepcopy(base)
        bad9["syntheticNotice"] = "Non-ASCII \u2014 dash"
        with self.assertRaises(ConfigError):
            parse_mpg_sim_input(bad9)

    def test_all_trace_ids_exist_in_hardware_mpg01_registers(self) -> None:
        di = json.loads((REPO_ROOT / "hardware/mpg01/design-inputs.json").read_text(encoding="utf-8"))
        available = {p["id"] for p in di["parameters"]}
        ic_text = (REPO_ROOT / "hardware/mpg01/interface-control.md").read_text(encoding="utf-8")
        available.update(re.findall(r"\|\s*(IF-MPG-[A-Z]+-\d{3})\s*\|", ic_text))
        for rel, col in (
            ("hardware/mpg01/safety/hazard-register.csv", "hazard_id"),
            ("hardware/mpg01/safety/safety-requirements.csv", "requirement_id"),
            ("hardware/mpg01/mechanical/load-case-register.csv", "load_case_id"),
        ):
            with (REPO_ROOT / rel).open(newline="", encoding="utf-8") as fh:
                available.update(row[col] for row in csv.DictReader(fh, strict=True))

        for rel in (MPG_SIM_DINING_RUSH_REL, MPG_SIM_TOWER_4L2B_REL):
            sc = load_mpg_sim_input(REPO_ROOT / rel)
            missing = set(sc.trace_ids) - available
            self.assertFalse(missing, f"{rel} references missing hardware/mpg01 traceIds: {sorted(missing)}")

        for reason, mapping in REASON_TRACE_MAP.items():
            for grp in ("requirements", "hazards", "interfaces"):
                missing = set(mapping[grp]) - available
                self.assertFalse(missing, f"REASON_TRACE_MAP[{reason}][{grp}] missing IDs: {sorted(missing)}")

    def test_determinism_svg_xml_ascii_symlink_rejection_and_cli(self) -> None:
        scenario = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            b1 = export_mpg_sim(scenario, tmp1)
            b2 = export_mpg_sim(scenario, tmp2)
            self.assertEqual(b1["artifacts"], b2["artifacts"])
            for fname in ("result.json", "timeline.svg", "mpg01_puzzle_physics.xml"):
                raw1 = (Path(tmp1) / fname).read_bytes()
                raw2 = (Path(tmp2) / fname).read_bytes()
                self.assertEqual(raw1, raw2, f"{fname} is not byte-identical across runs")
                text = raw1.decode("ascii")
                self.assertTrue(text.isascii())
                self.assertNotIn("/home/vscode", text)
                self.assertNotIn("/workspace", text)
            ET.fromstring((Path(tmp1) / "timeline.svg").read_text(encoding="ascii"))
            ET.fromstring((Path(tmp1) / "mpg01_puzzle_physics.xml").read_text(encoding="ascii"))

            # Symlink directory rejection
            sym_dir = Path(tmp1) / "sym_out"
            sym_dir.symlink_to(Path(tmp2))
            with self.assertRaises(OSError):
                export_mpg_sim(scenario, sym_dir)

            # Symlink file rejection
            sym_target_dir = Path(tmp1) / "sym_file_dir"
            sym_target_dir.mkdir()
            (sym_target_dir / "timeline.svg").symlink_to(Path(tmp2) / "timeline.svg")
            with self.assertRaises(OSError):
                export_mpg_sim(scenario, sym_target_dir)

            # Standalone CLI execution
            cli_out = Path(tmp1) / "cli_run"
            env = dict(os.environ)
            env["PYTHONPATH"] = str(REPO_ROOT / "src")
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "open_construction_equipment.mpg_sim",
                    "--input",
                    str(REPO_ROOT / MPG_SIM_DINING_RUSH_REL),
                    "--output-dir",
                    str(cli_out),
                    "--json",
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            parsed = json.loads(proc.stdout)
            self.assertEqual(parsed["scenarioId"], scenario.scenario_id)
            self.assertTrue((cli_out / "timeline.svg").is_file())
            self.assertTrue((cli_out / "mpg01_puzzle_physics.xml").is_file())


class TestMpgSimOptionalExternal(unittest.TestCase):
    def test_jsonschema_draft202012_positive_and_negative(self) -> None:
        try:
            import jsonschema
        except ImportError:
            if REQUIRE_OPTIONAL:
                self.fail("jsonschema required when OCE_RUN_OPTIONAL_EXTERNAL_TESTS=1")
            self.skipTest("optional jsonschema package not installed")

        in_schema = json.loads((REPO_ROOT / "schemas/mpg-sim-input.schema.json").read_text(encoding="utf-8"))
        out_schema = json.loads((REPO_ROOT / "schemas/mpg-sim-result.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(in_schema)
        jsonschema.Draft202012Validator.check_schema(out_schema)

        for rel in (MPG_SIM_DINING_RUSH_REL, MPG_SIM_TOWER_4L2B_REL):
            in_doc = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
            jsonschema.validate(in_doc, in_schema)
            res = run_mpg_simulation(parse_mpg_sim_input(in_doc))
            out_doc = json.loads(mpg_sim_result_json(res))
            jsonschema.validate(out_doc, out_schema)

            # Negative unknown-property check on input & result
            bad_in = copy.deepcopy(in_doc)
            bad_in["systemConfig"]["rogueParam"] = 1
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(bad_in, in_schema)

            bad_out = copy.deepcopy(out_doc)
            bad_out["gridSummary"]["rogueMetric"] = 99
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(bad_out, out_schema)

    def test_live_mujoco_kinematics_drop_latch_arrest_and_spring_failsafe(self) -> None:
        try:
            import mujoco
            import numpy as np
        except ImportError:
            if REQUIRE_OPTIONAL:
                self.fail("mujoco and numpy required when OCE_RUN_OPTIONAL_EXTERNAL_TESTS=1")
            self.skipTest("optional mujoco package not installed")

        # 1. Verify BOTH 2Lx3B and 4Lx2B MJCF models compile and settle stably with zero NaN
        for rel in (MPG_SIM_DINING_RUSH_REL, MPG_SIM_TOWER_4L2B_REL):
            sc = load_mpg_sim_input(REPO_ROOT / rel)
            xml_text = generate_mpg_mujoco_xml(sc)
            model = mujoco.MjModel.from_xml_string(xml_text)
            data = mujoco.MjData(model)
            mujoco.mj_forward(model, data)
            for _ in range(500):
                mujoco.mj_step(model, data)
            self.assertTrue(np.all(np.isfinite(data.qpos)))
            self.assertTrue(np.all(np.isfinite(data.qvel)))
            self.assertLess(float(np.max(np.abs(data.qvel))), 1e-3)

        # 2. Detailed 2Lx3B physics verification using strictly named access (MuJoCo 3.x best practice)
        sc_2l3b = load_mpg_sim_input(REPO_ROOT / MPG_SIM_DINING_RUSH_REL)
        model = mujoco.MjModel.from_xml_string(generate_mpg_mujoco_xml(sc_2l3b))
        data = mujoco.MjData(model)

        # 2a. Healthy hydraulic hold: upper pallet P_U1 floats cleanly above mechanical pawls (zero touch force)
        for _ in range(500):
            mujoco.mj_step(model, data)
        q_hold = float(data.joint("lift_p_u1_joint").qpos[0])
        self.assertGreater(q_hold, -0.010)
        self.assertLess(float(data.sensor("latch_b1_left_touch").data[0]), 1.0)
        self.assertLess(float(data.sensor("latch_b1_right_touch").data[0]), 1.0)

        # 2b. Simulated hydraulic hose burst (LC-MPG-007): zero actuator force, pawls remain engaged (ctrl=0)
        lift_act_id = model.actuator("lift_p_u1_act").id
        saved_lift_fr = model.actuator_forcerange[lift_act_id].copy()
        model.actuator_forcerange[lift_act_id] = [0.0, 0.0]
        for _ in range(750):
            mujoco.mj_step(model, data)
        q_arrest = float(data.joint("lift_p_u1_joint").qpos[0])
        z_arrest = float(data.body("pallet_p_u1").xpos[2])
        f_left = float(data.sensor("latch_b1_left_touch").data[0])
        f_right = float(data.sensor("latch_b1_right_touch").data[0])
        expected_weight_n = (380.0 + 2200.0) * 9.80665
        self.assertGreater(q_arrest, -0.025, "pallet fell past mechanical drop-latch pawl!")
        self.assertGreater(z_arrest, 2.13, "pallet penetrated toward ground bay!")
        self.assertAlmostEqual(f_left + f_right, expected_weight_n, delta=expected_weight_n * 0.02)
        self.assertAlmostEqual(f_left, f_right, delta=expected_weight_n * 0.02)
        model.actuator_forcerange[lift_act_id] = saved_lift_fr

        # 2c. Fail-safe spring-return anti-drop latch (SR-MPG-002): electrical power loss auto-engages pawls!
        mujoco.mj_resetData(model, data)
        latch_act_id = model.actuator("latch_b1_act").id
        saved_latch_fr = model.actuator_forcerange[latch_act_id].copy()
        data.actuator("latch_b1_act").ctrl = 0.14
        for _ in range(400):
            mujoco.mj_step(model, data)
        self.assertGreater(float(data.joint("latch_b1_left_joint").qpos[0]), 0.10)
        # Cut latch solenoid electrical power -> passive spring returns both pawls to engaged safe state (0.0)
        model.actuator_forcerange[latch_act_id] = [0.0, 0.0]
        for _ in range(600):
            mujoco.mj_step(model, data)
        self.assertLess(float(data.joint("latch_b1_left_joint").qpos[0]), 0.005)
        self.assertLess(float(data.joint("latch_b1_right_joint").qpos[0]), 0.005)
        model.actuator_forcerange[latch_act_id] = saved_latch_fr

        # 2d. Full coordinated puzzle retrieval: shift P_G1 -> Bay 0, retract Bay 1 pawls, lower P_U1 -> ground Bay 1
        mujoco.mj_resetData(model, data)
        data.actuator("shuttle_p_g1_act").ctrl = -2.60
        for _ in range(2500):
            mujoco.mj_step(model, data)
        self.assertAlmostEqual(float(data.body("pallet_p_g1").xpos[0]), -2.60, delta=0.01)

        data.actuator("latch_b1_act").ctrl = 0.14
        for _ in range(400):
            mujoco.mj_step(model, data)
        for step in range(3000):
            data.actuator("lift_p_u1_act").ctrl = -2.05 * min(1.0, step / 2000.0)
            mujoco.mj_step(model, data)
        self.assertAlmostEqual(float(data.body("pallet_p_u1").xpos[2]), 0.120, delta=0.01)
        self.assertTrue(np.all(np.isfinite(data.qpos)))


if __name__ == "__main__":
    unittest.main()

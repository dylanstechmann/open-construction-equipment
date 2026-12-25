# SPDX-License-Identifier: Apache-2.0
"""Deep verification tests for OCE-CTL-01 <-> ACMS-01 engineering modules.

Covers:
- Pillar 1: live OCE design inputs (frozen OceDesignInputs & JSON dict
  compatibility), live ADR-0002 alignment, 22-interface audit, 10 contradictions,
  bounded TBD parametric sensitivity sweeps, and negative loader/pin-drift/symlink tests.
- Pillar 2: exact 4-state / 17-reason OCE SF1 supervisory gate boundary rules,
  automated SF1 parity lockstep against both SafetySupervisor and C++17
  firmware/ctl01/command_gate.hpp, ACMS-IF-016 / CY-17 / CY-23 controller-side
  command verification, downhill stopping-distance physics, and 8 T4 fault scenarios.
- Pillar 3: normative M2 & gallery geometry, 1.35 m pinch mutual exclusion,
  2.0 s lease expiry dual stop, per-machine SF0 latches, <30 s deadlock
  resolution, <10 min recovery ladder, and swept-OBB/trace invariants.
- Determinism (PYTHONHASHSEED=0 vs 42), offline HTML/CSP SHA-256/pure ASCII/zero ../,
  Node.js syntax & mock-DOM + SVG audit, CLI lifecycle parity, and strict
  isolation from Study 1-2 modules.
"""

from __future__ import annotations

import ast
import base64
import copy
from dataclasses import FrozenInstanceError, fields, replace
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

from open_construction_equipment import (
    acms_alignment as oce_alignment,
    acms_engineering as engineering_sim,
    acms_pinch_coordination as pinch_coordination,
    acms_safety_gate as safety_gate,
)
from open_construction_equipment.models import Command, Pose, Telemetry
from open_construction_equipment.safety import Reason, SupervisorState


class Pillar1OceAlignmentTests(unittest.TestCase):
    def test_live_design_inputs_preserve_all_statuses_and_tbds(self) -> None:
        di = oce_alignment.load_oce_design_inputs(ROOT)
        self.assertIsInstance(di, oce_alignment.OceDesignInputs)
        with self.assertRaises(FrozenInstanceError):
            di.platform = "MUTATED"  # type: ignore[misc]

        self.assertEqual(di.platform, "OCE-CTL-01")
        self.assertEqual(di.parameter_count, 24)
        self.assertEqual(di.status_counts, {"target": 8, "assumption": 6, "TBD": 10})
        self.assertEqual(di.adr0002_references, ("DI-SAF-001", "DI-SOF-001"))
        for param in di.parameters:
            if param.status == "TBD":
                self.assertIsNone(param.value, f"TBD parameter {param.param_id} must never be upgraded")

        adr = oce_alignment.verify_adr0002_alignment(ROOT, di)
        self.assertTrue(adr["all_clauses_aligned"], adr)
        self.assertEqual(adr["referenced_design_inputs"], ["DI-SAF-001", "DI-SOF-001"])

        by_id = di.by_id
        self.assertEqual((by_id["DI-MASS-001"].value, by_id["DI-MASS-001"].unit), (2200, "kg"))
        self.assertEqual((by_id["DI-ROC-001"].value, by_id["DI-ROC-001"].unit), (500, "kg"))
        self.assertEqual((by_id["DI-BAT-V001"].value, by_id["DI-BAT-V001"].unit), (96, "V"))
        self.assertEqual((by_id["DI-BAT-E001"].value, by_id["DI-BAT-E001"].unit), (30, "kWh"))
        self.assertEqual((by_id["DI-TRAC-P001"].value, by_id["DI-TRAC-P001"].unit), (15, "kW"))
        self.assertEqual((by_id["DI-HYD-P001"].value, by_id["DI-HYD-P001"].unit), (10, "kW"))
        self.assertEqual((by_id["DI-ENV-W001"].value, by_id["DI-ENV-W001"].unit), (1.5, "m"))
        self.assertEqual((by_id["DI-SPD-001"].value, by_id["DI-SPD-001"].unit), (6, "km/h"))

        di_dict = di.as_dict()
        self.assertNotIn("_by_id", di_dict)
        json.dumps(di_dict, allow_nan=False)
        self.assertEqual(di_dict["platform"], "OCE-CTL-01")
        self.assertEqual(di_dict["parameter_count"], 24)
        self.assertEqual(di_dict["adr0002_references"], ["DI-SAF-001", "DI-SOF-001"])

        self.assertEqual(
            oce_alignment.evaluate_machine_compatibility(di),
            oce_alignment.evaluate_machine_compatibility(di_dict),
        )
        self.assertEqual(
            oce_alignment.detect_engineering_contradictions(ROOT, di),
            oce_alignment.detect_engineering_contradictions(ROOT, di_dict),
        )
        self.assertEqual(
            oce_alignment.compute_tbd_parametric_sensitivity(di),
            oce_alignment.compute_tbd_parametric_sensitivity(di_dict),
        )
        self.assertEqual(
            safety_gate.run_pillar2_analysis(oce_inputs=di),
            safety_gate.run_pillar2_analysis(oce_inputs=di_dict),
        )

    def test_full_22_oce_interface_coverage_and_if030_defects(self) -> None:
        oce_ifaces = oce_alignment.load_oce_interfaces(ROOT)
        self.assertEqual(len(oce_ifaces), 22)
        audit = oce_alignment.audit_oce_acms_interfaces(ROOT)
        self.assertEqual(audit["acms_register_row_count"], 61)
        self.assertEqual(audit["oce_interface_count"], 22)
        self.assertEqual(audit["mapped_count"], 3)
        self.assertEqual(audit["unmapped_count"], 19)
        self.assertEqual(audit["mapped_oce_interfaces"], ["IF-MEC-003", "IF-MEC-004", "IF-SRV-001"])
        for expected_unmapped in ("IF-SAF-001", "IF-SAF-002", "IF-HV-004", "IF-MEC-007", "IF-HYD-001", "IF-DAT-002"):
            self.assertIn(expected_unmapped, audit["unmapped_oce_interfaces"])
        if030 = audit["acms_if_030_audit"]
        self.assertEqual(if030["row"]["safety_security"], "none")
        self.assertEqual(if030["row"]["verification"], "payload-check-none")
        self.assertEqual(if030["defect_count"], 3)

        cov_by_id = {row["id"]: row for row in audit["coverage_matrix"]}
        for mapped_id in ("IF-MEC-003", "IF-MEC-004", "IF-SRV-001"):
            self.assertEqual(cov_by_id[mapped_id]["mapping_status"], "mapped_defective")
            self.assertIn("ACMS-IF-030", cov_by_id[mapped_id]["defective_acms_ids"])
        for unmapped_id in audit["unmapped_oce_interfaces"]:
            self.assertEqual(cov_by_id[unmapped_id]["mapping_status"], "unmapped")
            self.assertEqual(cov_by_id[unmapped_id]["defective_acms_ids"], [])

    def test_all_10_engineering_contradictions_detected_with_exact_margins(self) -> None:
        report = oce_alignment.run_pillar1_analysis(ROOT)
        self.assertEqual(report["verdict"], "DOES NOT SERVE")
        self.assertTrue(report["adr0002_clause_alignment"]["all_clauses_aligned"])
        contradictions = report["contradictions"]
        self.assertEqual(len(contradictions), 10)
        self.assertEqual([c["id"] for c in contradictions], [f"ENG-C{i:02d}" for i in range(1, 11)])
        for item in contradictions:
            self.assertEqual(item["status"], "FAIL", f"{item['id']} should fail")
            self.assertTrue(item["quantitative_checks"])

        by_id = {c["id"]: c for c in contradictions}

        c01_checks = by_id["ENG-C01"]["quantitative_checks"]
        self.assertEqual(c01_checks[0]["margin"], -19)
        self.assertEqual(c01_checks[1]["margin"], -3)
        self.assertEqual(c01_checks[2]["margin"], -400.0)
        self.assertEqual(c01_checks[3]["margin"], -15.0)
        self.assertTrue(all(chk["pass"] is False for chk in c01_checks))

        c02_checks = by_id["ENG-C02"]["quantitative_checks"]
        self.assertEqual(c02_checks[0]["actual"], 3)
        self.assertEqual(c02_checks[0]["margin"], -3)
        self.assertFalse(c02_checks[0]["pass"])
        g_sin_15 = safety_gate.GRAVITY_MPS2 * (0.15 / math.hypot(1.0, 0.15))
        for chk_idx, v_site, expected_pass in (
            (3, 6.0 / 3.6, True),
            (4, 8.0 / 3.6, False),
            (5, 15.0 / 3.6, False),
        ):
            expected_req_a = (v_site * v_site) / (2.0 * (1.20 - v_site * 0.10)) + g_sin_15
            self.assertAlmostEqual(c02_checks[chk_idx]["actual"], expected_req_a, places=3)
            self.assertEqual(c02_checks[chk_idx]["pass"], expected_pass)

        c03_checks = by_id["ENG-C03"]["quantitative_checks"]
        self.assertEqual([chk["margin"] for chk in c03_checks], [-12.0, -27.0, -100.0, -170.0])
        self.assertTrue(all(chk["pass"] is False for chk in c03_checks))

        c04_margins = [chk["margin"] for chk in by_id["ENG-C04"]["quantitative_checks"]]
        self.assertIn(-25.0, c04_margins)
        self.assertIn(-175.0, c04_margins)
        self.assertIn(-375.0, c04_margins)

        c05_checks = by_id["ENG-C05"]["quantitative_checks"]
        self.assertAlmostEqual(c05_checks[0]["actual"], math.hypot(1.6, 0.9), places=4)
        self.assertAlmostEqual(c05_checks[0]["margin"], 1.80 - math.hypot(1.6, 0.9), places=4)
        self.assertEqual(c05_checks[1]["margin"], 0.0)
        self.assertAlmostEqual(c05_checks[2]["margin"], -0.10, places=4)

        c06_checks = by_id["ENG-C06"]["quantitative_checks"]
        self.assertEqual(c06_checks[0]["actual"], 0.0)
        self.assertEqual(c06_checks[2]["margin"], -350.0)
        self.assertEqual(c06_checks[3]["margin"], -250.0)
        self.assertEqual(c06_checks[4]["margin"], -100.0)
        self.assertFalse(c06_checks[4]["pass"])

        pin_check = report["corpus_pin_verification"]
        self.assertEqual(pin_check["total_pins"], 13)
        self.assertEqual(pin_check["matched_pins"], 13)
        self.assertTrue(pin_check["all_matched"])
        self.assertEqual(pin_check["missing_clauses"], [])

        required_keys = {"id", "stage", "role", "compatibility_flags", "energy_spec", "source"}
        compat_by_id = {entry["id"]: entry for entry in report["machine_compatibility"]}
        self.assertEqual(len(compat_by_id), 24)
        for entry in compat_by_id.values():
            self.assertTrue(required_keys <= set(entry.keys()), entry["id"])
        self.assertEqual(compat_by_id["OCE-CTL-01"]["door_clearance_margin_m"], -0.3)
        self.assertEqual(compat_by_id["OCE-CTL-01"]["pinch_clearance_margin_m"], -0.15)
        self.assertIn("ARM_8KG_BELOW_20KG_MODULE(-12kg)", compat_by_id["DD06-FLT-002"]["compatibility_flags"])
        self.assertIn(
            "DN100_EXCEEDS_40_75MM_DRAIN_MANIFOLD(-25mm_to_-60mm)",
            compat_by_id["DD06-FLT-006"]["compatibility_flags"],
        )
        for tbd_id in ("MC-12", "MC-13", "MC-14"):
            self.assertIn("ENVELOPE_UNSPECIFIED_TBD", compat_by_id[tbd_id]["compatibility_flags"])

        c07_checks = by_id["ENG-C07"]["quantitative_checks"]
        self.assertAlmostEqual(c07_checks[0]["actual"], math.hypot(1.10, 0.70), places=4)
        self.assertLess(c07_checks[0]["margin"], -0.10)
        self.assertEqual(c07_checks[3]["actual"], 0.85)
        self.assertEqual(c07_checks[3]["limit"], 1.0607)
        self.assertEqual(c07_checks[3]["margin"], -0.2107)
        self.assertFalse(c07_checks[3]["pass"])

        c08_checks = by_id["ENG-C08"]["quantitative_checks"]
        self.assertEqual(c08_checks[0]["margin"], -1)
        self.assertEqual(c08_checks[1]["margin"], -3)
        self.assertEqual(c08_checks[2]["margin"], -2)

        c09_checks = by_id["ENG-C09"]["quantitative_checks"]
        self.assertEqual(c09_checks[0]["margin"], -25.0)
        self.assertEqual(c09_checks[1]["margin"], -60.0)
        self.assertEqual(c09_checks[2]["actual"], 3)
        self.assertEqual(c09_checks[3]["margin"], -35.0)

        c10_checks = by_id["ENG-C10"]["quantitative_checks"]
        self.assertEqual(c10_checks[0]["margin"], -48.0)
        self.assertAlmostEqual(c10_checks[1]["actual"], 62.5, places=2)
        self.assertEqual(c10_checks[2]["margin"], -180.0)
        self.assertEqual(c10_checks[3]["margin"], -60.0)

    def test_tbd_parametric_sensitivity_sweeps_are_bounded_and_labeled(self) -> None:
        di = oce_alignment.load_oce_design_inputs(ROOT)
        sens = oce_alignment.compute_tbd_parametric_sensitivity(di)
        json.dumps(sens, allow_nan=False)
        self.assertIn("TBD", sens["epistemic_label"])
        thresholds = sens["thresholds"]
        self.assertEqual(thresholds["t4_max_speed_mps"], 1.20)
        self.assertEqual(thresholds["ctl01_manual_speed_mps"], round(6.0 / 3.6, 4))
        self.assertEqual(thresholds["static_tipping_min_sf"], 2.0)
        self.assertEqual(thresholds["iso_ctl_35pct_sf"], round(1.0 / 0.35, 4))
        self.assertEqual(thresholds["dynamic_braking_min_sf"], 1.5)
        self.assertEqual(thresholds["thermal_block_h"], 1.0)
        self.assertEqual(thresholds["thermal_target_h"], 2.0)

        brk = sens["braking_deceleration_sweep"]
        self.assertEqual(len(brk), 7)
        caps = [row["odd_speed_cap_15pct_mps"] for row in brk]
        self.assertEqual(caps, sorted(caps))
        self.assertFalse(brk[1]["ctl01_manual_within_1_20m_on_15pct"])
        self.assertTrue(brk[3]["ctl01_manual_within_1_20m_on_15pct"])
        hyd = sens["hydraulic_pressure_flow_sweep"]
        flows = [row["max_flow_lpm"] for row in hyd]
        self.assertEqual(flows, sorted(flows, reverse=True))
        self.assertTrue(all(row["auxiliary_circuit_available"] is False for row in hyd))
        thm = sens["thermal_endurance_sweep"]
        runtimes = [row["estimated_runtime_h"] for row in thm]
        self.assertEqual(runtimes, sorted(runtimes, reverse=True))
        stab = sens["downhill_tipping_stability_sweep"]
        self.assertEqual(len(stab), 27)
        for row in stab:
            self.assertLess(row["dynamic_braking_tipping_factor_at_3mps2"], row["static_tipping_factor"])
            self.assertIn("meets_iso_ctl_35pct_margin", row)
            self.assertIn("meets_dynamic_braking_stability", row)
        z070 = [row for row in stab if math.isclose(row["veh_cg_height_m"], 0.70)]
        z085 = [row for row in stab if math.isclose(row["veh_cg_height_m"], 0.85)]
        self.assertEqual(len(z070), 9)
        self.assertEqual(len(z085), 9)
        self.assertTrue(all(row["meets_2x_iso_roc_margin"] for row in z070))
        worst_z085 = min(z085, key=lambda r: float(r["static_tipping_factor"]))
        self.assertAlmostEqual(float(worst_z085["static_tipping_factor"]), 1.973, places=3)
        self.assertFalse(worst_z085["meets_2x_iso_roc_margin"])
        self.assertFalse(worst_z085["meets_iso_ctl_35pct_margin"])

    def test_negative_pillar1_loader_pin_drift_and_symlink_containment(self) -> None:
        required_files = (
            "projects/acms01/BRIEF.md",
            "projects/acms01/BRIEF.sha256",
            oce_alignment.OCE_DESIGN_INPUTS_REL,
            oce_alignment.OCE_ICD_REL,
            oce_alignment.OCE_ADR0002_REL,
            oce_alignment.ACMS_REGISTER_REL,
            oce_alignment.ACMS_GATE_REGISTER_REL,
            oce_alignment.ACMS_ARCH_V1_REL,
            oce_alignment.ACMS_P0_PLAN_REL,
            oce_alignment.ACMS_DD02_REL,
            oce_alignment.ACMS_DD04_REL,
            oce_alignment.ACMS_DD05_REL,
            oce_alignment.ACMS_DD06_REL,
        )

        def _copy_corpus(dst_root: Path) -> None:
            for rel in required_files:
                dst = dst_root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, dst)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp) / "corpus"
            _copy_corpus(tmp_root)

            di_path = tmp_root / oce_alignment.OCE_DESIGN_INPUTS_REL
            orig_di = json.loads(di_path.read_text(encoding="utf-8"))
            bad_tbd = copy.deepcopy(orig_di)
            for item in bad_tbd["parameters"]:
                if item["status"] == "TBD":
                    item["value"] = 42.0
                    break
            di_path.write_text(json.dumps(bad_tbd), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "TBD parameter"):
                oce_alignment.load_oce_design_inputs(tmp_root)

            dup_di = copy.deepcopy(orig_di)
            dup_di["parameters"][1]["id"] = dup_di["parameters"][0]["id"]
            di_path.write_text(json.dumps(dup_di), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                oce_alignment.load_oce_design_inputs(tmp_root)
            di_path.write_text(json.dumps(orig_di), encoding="utf-8")

            arch_path = tmp_root / oce_alignment.ACMS_ARCH_V1_REL
            arch_orig = arch_path.read_text(encoding="utf-8")
            arch_path.write_text(arch_orig.replace("pinch is 1.35 m", "pinch is 1.40 m"), encoding="utf-8")
            drifted = oce_alignment.verify_corpus_pins_live(tmp_root)
            self.assertFalse(drifted["all_matched"])
            self.assertEqual(drifted["matched_pins"], 12)
            self.assertEqual(drifted["total_pins"], 13)
            self.assertEqual(drifted["missing_clauses"], ["v1_gallery_180_pinch_135_terminal_900"])
            arch_path.write_text(arch_orig, encoding="utf-8")

            outside = Path(tmp) / "outside.json"
            outside.write_text(json.dumps(orig_di), encoding="utf-8")
            di_path.unlink()
            di_path.symlink_to(outside)
            with self.assertRaisesRegex(OSError, "symlink"):
                oce_alignment.load_oce_design_inputs(tmp_root)


class Pillar2SafetyGateTests(unittest.TestCase):
    def test_sf1_exact_states_and_17_reason_codes_contract(self) -> None:
        self.assertEqual(safety_gate.SF1_STATES, ("disabled", "armed", "stopped", "fault"))
        self.assertEqual(len(safety_gate.SF1_REASON_CODES), 17)
        self.assertTrue(safety_gate.verify_supervisor_parity())

    def test_sf1_freshness_boundary_and_invalid_age_no_stale_misclassification(self) -> None:
        cfg = safety_gate.SF1GateConfig(heartbeat_timeout_s=0.50, localization_timeout_s=0.50)
        gate = safety_gate.OceSupervisoryGate(cfg)
        arm_out = gate.step(safety_gate.SF1StepInput(arm_request=True))
        self.assertEqual(arm_out.state, "armed")
        self.assertTrue(arm_out.command_permitted)

        out_eq = gate.step(
            safety_gate.SF1StepInput(
                telemetry_time_s=1.0,
                heartbeat_age_s=0.50,
                localization_age_s=0.50,
                proposed_linear_mps=0.40,
            )
        )
        self.assertEqual(out_eq.state, "armed")
        self.assertTrue(out_eq.command_permitted)
        self.assertEqual(out_eq.linear_mps, 0.40)
        self.assertEqual(out_eq.reasons, ())

        out_stale = gate.step(
            safety_gate.SF1StepInput(
                telemetry_time_s=1.1,
                heartbeat_age_s=0.501,
                localization_age_s=0.501,
                proposed_linear_mps=0.40,
            )
        )
        self.assertEqual(out_stale.state, "fault")
        self.assertFalse(out_stale.command_permitted)
        self.assertEqual(out_stale.linear_mps, 0.0)
        self.assertIn("STALE_HEARTBEAT", out_stale.reasons)
        self.assertIn("STALE_LOCALIZATION", out_stale.reasons)

        self.assertFalse(safety_gate._is_valid_number(10**400))
        for field_name in ("heartbeat_age_s", "localization_age_s"):
            for bad_age in (True, False, -0.01, float("nan"), float("inf"), -float("inf"), 10**400, "0.1", None):
                with self.subTest(field=field_name, bad_age=repr(bad_age)):
                    g2 = safety_gate.OceSupervisoryGate(cfg)
                    g2.step(safety_gate.SF1StepInput(arm_request=True))
                    kwargs: dict[str, object] = {
                        "telemetry_time_s": 1.0,
                        "heartbeat_age_s": 0.1,
                        "localization_age_s": 0.1,
                        "proposed_linear_mps": 0.3,
                        field_name: bad_age,
                    }
                    res = g2.step(safety_gate.SF1StepInput(**kwargs))  # type: ignore[arg-type]
                    self.assertEqual(res.state, "fault")
                    self.assertFalse(res.command_permitted)
                    self.assertEqual(res.linear_mps, 0.0)
                    self.assertIn("INVALID_TELEMETRY", res.reasons)
                    self.assertNotIn("STALE_HEARTBEAT", res.reasons)
                    self.assertNotIn("STALE_LOCALIZATION", res.reasons)

    def test_sf1_invalid_time_invalid_command_geometry_tilt_and_saturation(self) -> None:
        cfg = safety_gate.SF1GateConfig(
            max_linear_mps=0.80,
            max_yaw_rps=0.50,
            max_tilt_deg=15.0,
            footprint_radius_m=0.85,
            safety_margin_m=0.15,
            geofence=safety_gate.GeofenceBox(-5.0, 5.0, -5.0, 5.0),
            obstacles=(safety_gate.CircularObstacle(2.0, 0.0, 0.50),),
        )

        g = safety_gate.OceSupervisoryGate(cfg)
        g.step(safety_gate.SF1StepInput(arm_request=True))
        out = g.step(safety_gate.SF1StepInput(telemetry_time_s=-0.1))
        self.assertEqual(out.state, "fault")
        self.assertFalse(out.command_permitted)
        self.assertIn("INVALID_TIME", out.reasons)

        for cmd_field in ("proposed_linear_mps", "proposed_yaw_rps"):
            for bad_cmd in (float("nan"), float("inf"), True, False, 10**400, "fast", None):
                with self.subTest(cmd_field=cmd_field, bad_cmd=repr(bad_cmd)):
                    g = safety_gate.OceSupervisoryGate(cfg)
                    g.step(safety_gate.SF1StepInput(arm_request=True))
                    out = g.step(safety_gate.SF1StepInput(**{cmd_field: bad_cmd}))  # type: ignore[arg-type]
                    self.assertEqual(out.state, "fault")
                    self.assertFalse(out.command_permitted)
                    self.assertEqual(out.linear_mps, 0.0)
                    self.assertEqual(out.yaw_rps, 0.0)
                    self.assertIn("INVALID_COMMAND", out.reasons)

        for flag_field, expected_reason in (
            ("estop", "ESTOP"),
            ("protective_fault", "PROTECTIVE_FAULT"),
            ("human_pause", "HUMAN_PAUSE"),
            ("manual_override", "MANUAL_OVERRIDE"),
        ):
            for bad_bool in (None, "false"):
                with self.subTest(flag=flag_field, bad_bool=bad_bool):
                    gb = safety_gate.OceSupervisoryGate(cfg)
                    gb.step(safety_gate.SF1StepInput(arm_request=True))
                    out_b = gb.step(safety_gate.SF1StepInput(**{flag_field: bad_bool}))  # type: ignore[arg-type]
                    self.assertIn(expected_reason, out_b.reasons)
                    self.assertFalse(out_b.command_permitted)

        g = safety_gate.OceSupervisoryGate(cfg)
        g.step(safety_gate.SF1StepInput(arm_request=True))
        self.assertEqual(g.step(safety_gate.SF1StepInput(x_m=-4.01, y_m=0.0)).state, "armed")
        self.assertEqual(g.step(safety_gate.SF1StepInput(x_m=-4.15, y_m=0.0)).state, "armed")
        out_geo = g.step(safety_gate.SF1StepInput(x_m=-4.16, y_m=0.0))
        self.assertEqual(out_geo.state, "fault")
        self.assertIn("GEOFENCE_VIOLATION", out_geo.reasons)

        g = safety_gate.OceSupervisoryGate(cfg)
        g.step(safety_gate.SF1StepInput(arm_request=True))
        self.assertEqual(g.step(safety_gate.SF1StepInput(x_m=0.50, y_m=0.0)).state, "armed")
        out_obs = g.step(safety_gate.SF1StepInput(x_m=0.51, y_m=0.0))
        self.assertEqual(out_obs.state, "fault")
        self.assertIn("OBSTACLE_CLEARANCE", out_obs.reasons)

        g = safety_gate.OceSupervisoryGate(cfg)
        g.step(safety_gate.SF1StepInput(arm_request=True))
        self.assertEqual(g.step(safety_gate.SF1StepInput(tilt_deg=-15.0)).state, "armed")
        out_tilt = g.step(safety_gate.SF1StepInput(tilt_deg=15.1))
        self.assertEqual(out_tilt.state, "fault")
        self.assertIn("TILT_LIMIT", out_tilt.reasons)

        g = safety_gate.OceSupervisoryGate(cfg)
        g.step(safety_gate.SF1StepInput(arm_request=True))
        out_sat = g.step(safety_gate.SF1StepInput(proposed_linear_mps=1.50, proposed_yaw_rps=-1.20))
        self.assertEqual(out_sat.state, "armed")
        self.assertTrue(out_sat.command_permitted)
        self.assertEqual(out_sat.linear_mps, 0.80)
        self.assertEqual(out_sat.yaw_rps, -0.50)
        self.assertEqual(out_sat.reasons, ("COMMAND_SATURATED",))

        g_m1 = safety_gate.OceSupervisoryGate(cfg)
        g_m1.step(safety_gate.SF1StepInput(arm_request=True))
        out_m1 = g_m1.step(safety_gate.SF1StepInput(x_m=99.0, y_m=0.0, tilt_deg=float("nan")))
        self.assertEqual(out_m1.reasons, ("INVALID_TELEMETRY",))

        g_m2 = safety_gate.OceSupervisoryGate(cfg)
        g_m2.step(safety_gate.SF1StepInput(arm_request=True))
        out_m2 = g_m2.step(safety_gate.SF1StepInput(x_m=float("nan"), y_m=0.0, tilt_deg=45.0))
        self.assertEqual(out_m2.reasons, ("INVALID_TELEMETRY",))

        g_z = safety_gate.OceSupervisoryGate(cfg)
        g_z.step(safety_gate.SF1StepInput(arm_request=True))
        out_z = g_z.step(safety_gate.SF1StepInput(proposed_linear_mps=-0.0, proposed_yaw_rps=-0.0))
        self.assertEqual(math.copysign(1.0, out_z.linear_mps), 1.0)
        self.assertEqual(math.copysign(1.0, out_z.yaw_rps), 1.0)

        l_poly = safety_gate.GeofencePolygon(
            ((0.0, 0.0), (10.0, 0.0), (10.0, 4.0), (4.0, 4.0), (4.0, 10.0), (0.0, 10.0))
        )
        cfg_poly = safety_gate.SF1GateConfig(footprint_radius_m=0.85, safety_margin_m=0.15, geofence=l_poly)
        g_p = safety_gate.OceSupervisoryGate(cfg_poly)
        g_p.step(safety_gate.SF1StepInput(x_m=2.0, y_m=2.0, arm_request=True))
        self.assertEqual(g_p.step(safety_gate.SF1StepInput(x_m=7.0, y_m=2.0)).state, "armed")
        out_notch = g_p.step(safety_gate.SF1StepInput(x_m=7.0, y_m=7.0))
        self.assertEqual(out_notch.state, "fault")
        self.assertIn("GEOFENCE_VIOLATION", out_notch.reasons)
        g_p2 = safety_gate.OceSupervisoryGate(cfg_poly)
        g_p2.step(safety_gate.SF1StepInput(x_m=2.0, y_m=2.0, arm_request=True))
        out_reflex = g_p2.step(safety_gate.SF1StepInput(x_m=3.5, y_m=3.5))
        self.assertEqual(out_reflex.state, "fault")
        self.assertIn("GEOFENCE_VIOLATION", out_reflex.reasons)

        with self.assertRaises(ValueError):
            safety_gate.SF1GateConfig(max_linear_mps=-1.0)
        with self.assertRaises(ValueError):
            safety_gate.SF1GateConfig(heartbeat_timeout_s=float("nan"))
        with self.assertRaises(ValueError):
            safety_gate.GeofenceBox(5.0, -5.0, 0.0, 1.0)

    def test_sf1_pause_never_downgrades_fault_and_reset_rearm_rules(self) -> None:
        gate = safety_gate.OceSupervisoryGate()
        out = gate.step(safety_gate.SF1StepInput(arm_request=True, proposed_linear_mps=0.2))
        self.assertEqual(out.state, "disabled")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.reasons, ("ARM_REQUIRES_ZERO",))

        out = gate.step(safety_gate.SF1StepInput(arm_request=True))
        self.assertEqual(out.state, "armed")
        self.assertTrue(out.command_permitted)

        out_armed_reset = gate.step(safety_gate.SF1StepInput(reset_request=True, proposed_linear_mps=0.25))
        self.assertEqual(out_armed_reset.state, "armed")
        self.assertTrue(out_armed_reset.command_permitted)
        self.assertEqual(out_armed_reset.reasons, ())

        out = gate.step(safety_gate.SF1StepInput(human_pause=True, proposed_linear_mps=0.3))
        self.assertEqual(out.state, "stopped")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.linear_mps, 0.0)
        self.assertIn("HUMAN_PAUSE", out.latched_causes)

        out = gate.step(safety_gate.SF1StepInput(proposed_linear_mps=0.3))
        self.assertEqual(out.state, "stopped")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.linear_mps, 0.0)

        out_stop_nz = gate.step(safety_gate.SF1StepInput(reset_request=True, proposed_linear_mps=0.2))
        self.assertEqual(out_stop_nz.state, "stopped")
        self.assertFalse(out_stop_nz.command_permitted)
        self.assertIn("RESET_REQUIRES_ZERO", out_stop_nz.reasons)

        out = gate.step(safety_gate.SF1StepInput(reset_request=True, arm_request=True))
        self.assertEqual(out.state, "disabled")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.reasons, ("RESET_COMPLETE",))

        self.assertEqual(gate.step(safety_gate.SF1StepInput(arm_request=True)).state, "armed")
        out = gate.step(safety_gate.SF1StepInput(estop=True, proposed_linear_mps=0.5))
        self.assertEqual(out.state, "fault")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.latched_causes, ("ESTOP",))

        out = gate.step(safety_gate.SF1StepInput(estop=True, reset_request=True))
        self.assertEqual(out.state, "fault")
        self.assertFalse(out.command_permitted)
        self.assertIn("RESET_CAUSE_ACTIVE", out.reasons)
        self.assertIn("ESTOP", out.reasons)

        out = gate.step(safety_gate.SF1StepInput(human_pause=True, manual_override=True))
        self.assertEqual(out.state, "fault")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.latched_causes, ("ESTOP",))
        self.assertIn("HUMAN_PAUSE", out.reasons)
        self.assertIn("MANUAL_OVERRIDE", out.reasons)
        self.assertIn("ESTOP", out.reasons)

        out = gate.step(safety_gate.SF1StepInput(reset_request=True, proposed_yaw_rps=0.1))
        self.assertEqual(out.state, "fault")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.latched_causes, ("ESTOP",))
        self.assertIn("RESET_REQUIRES_ZERO", out.reasons)
        self.assertIn("ESTOP", out.reasons)

        out = gate.step(safety_gate.SF1StepInput(reset_request=True, arm_request=True))
        self.assertEqual(out.state, "disabled")
        self.assertFalse(out.command_permitted)
        self.assertEqual(out.reasons, ("RESET_COMPLETE",))
        self.assertEqual(out.latched_causes, ())

        out = gate.step(safety_gate.SF1StepInput(arm_request=True))
        self.assertEqual(out.state, "armed")
        self.assertTrue(out.command_permitted)

        g_idle = safety_gate.OceSupervisoryGate()
        out_idle = g_idle.step(safety_gate.SF1StepInput(reset_request=True))
        self.assertEqual(out_idle.state, "disabled")
        self.assertFalse(out_idle.command_permitted)
        self.assertEqual(out_idle.reasons, ())

        g_up = safety_gate.OceSupervisoryGate()
        g_up.step(safety_gate.SF1StepInput(arm_request=True))
        g_up.step(safety_gate.SF1StepInput(human_pause=True))
        out_up = g_up.step(safety_gate.SF1StepInput(protective_fault=True))
        self.assertEqual(out_up.state, "fault")
        self.assertEqual(out_up.latched_causes, ("PROTECTIVE_FAULT",))

        g_chain = safety_gate.OceSupervisoryGate()
        g_chain.step(safety_gate.SF1StepInput(arm_request=True))
        g_chain.step(safety_gate.SF1StepInput(estop=True))
        out_chain = g_chain.step(safety_gate.SF1StepInput(heartbeat_age_s=1.0))
        self.assertEqual(out_chain.state, "fault")
        self.assertEqual(out_chain.reasons, ("STALE_HEARTBEAT",))
        self.assertEqual(out_chain.latched_causes, ("STALE_HEARTBEAT",))

        g_stop = safety_gate.OceSupervisoryGate()
        g_stop.step(safety_gate.SF1StepInput(arm_request=True))
        g_stop.step(safety_gate.SF1StepInput(human_pause=True))
        out_stop = g_stop.step(safety_gate.SF1StepInput(manual_override=True))
        self.assertEqual(out_stop.state, "stopped")
        self.assertEqual(out_stop.reasons, ("MANUAL_OVERRIDE",))
        self.assertEqual(out_stop.latched_causes, ("MANUAL_OVERRIDE",))

    def test_sf1_all_17_reason_codes_reachable(self) -> None:
        observed: set[str] = set()
        cfg = safety_gate.SF1GateConfig(
            heartbeat_timeout_s=0.5,
            localization_timeout_s=0.5,
            max_linear_mps=0.5,
            max_tilt_deg=10.0,
            footprint_radius_m=0.5,
            safety_margin_m=0.1,
            geofence=safety_gate.GeofenceBox(-2.0, 2.0, -2.0, 2.0),
            obstacles=(safety_gate.CircularObstacle(1.0, 0.0, 0.3),),
        )
        samples = [
            safety_gate.SF1StepInput(arm_request=True, proposed_linear_mps=0.1),
            safety_gate.SF1StepInput(estop=True, protective_fault=True, reset_request=True),
            safety_gate.SF1StepInput(human_pause=True, manual_override=True),
            safety_gate.SF1StepInput(heartbeat_age_s=0.6, localization_age_s=0.6),
            safety_gate.SF1StepInput(heartbeat_age_s=-0.1, telemetry_time_s=-1.0, proposed_linear_mps=float("nan")),
            safety_gate.SF1StepInput(x_m=1.9, y_m=0.0, tilt_deg=12.0),
            safety_gate.SF1StepInput(x_m=0.5, y_m=0.0),
        ]
        for sample in samples:
            g = safety_gate.OceSupervisoryGate(cfg)
            observed.update(g.step(sample).reasons)
        g = safety_gate.OceSupervisoryGate(cfg)
        g.step(safety_gate.SF1StepInput(estop=True))
        observed.update(g.step(safety_gate.SF1StepInput(reset_request=True, proposed_linear_mps=0.1)).reasons)
        observed.update(g.step(safety_gate.SF1StepInput(reset_request=True)).reasons)
        g.step(safety_gate.SF1StepInput(arm_request=True))
        observed.update(g.step(safety_gate.SF1StepInput(proposed_linear_mps=1.0)).reasons)
        self.assertEqual(observed, set(safety_gate.SF1_REASON_CODES))

    def test_sf1_parity_lockstep_against_safety_supervisor_and_command_gate_hpp(self) -> None:
        """Automated SF1 lockstep differential tests against SafetySupervisor and command_gate.hpp."""
        status_indicators = {Reason.DISABLED.value, Reason.ARMED.value, Reason.OK.value}

        # 1. Full 17-reason Python lockstep vs SafetySupervisor (all 4 states, boundaries, poisoned inputs)
        cfg = safety_gate.SF1GateConfig(
            heartbeat_timeout_s=0.30,
            localization_timeout_s=0.30,
            max_linear_mps=0.80,
            max_yaw_rps=0.90,
            max_tilt_deg=15.0,
            footprint_radius_m=0.85,
            safety_margin_m=0.15,
            geofence=safety_gate.GeofenceBox(-10.0, 10.0, -10.0, 10.0),
            obstacles=(safety_gate.CircularObstacle(4.0, 0.0, 0.50),),
        )
        py_sequences = [
            # Arm failure -> arm -> exact boundary freshness -> saturation -> pause -> no auto-resume -> reset non-zero -> reset+arm -> rearm
            [
                safety_gate.SF1StepInput(arm_request=True, proposed_linear_mps=0.2),
                safety_gate.SF1StepInput(arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.1, heartbeat_age_s=0.30, localization_age_s=0.30, proposed_linear_mps=0.5),
                safety_gate.SF1StepInput(telemetry_time_s=0.2, proposed_linear_mps=1.5, proposed_yaw_rps=-1.2),
                safety_gate.SF1StepInput(telemetry_time_s=0.3, human_pause=True, proposed_linear_mps=0.4),
                safety_gate.SF1StepInput(telemetry_time_s=0.4, proposed_linear_mps=0.4),
                safety_gate.SF1StepInput(telemetry_time_s=0.5, reset_request=True, proposed_linear_mps=0.1),
                safety_gate.SF1StepInput(telemetry_time_s=0.6, reset_request=True, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.7, arm_request=True),
            ],
            # Stale localization & heartbeat -> pause/override priority -> reset cause active -> zero reset
            [
                safety_gate.SF1StepInput(arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.1, heartbeat_age_s=0.301, localization_age_s=0.301, proposed_linear_mps=0.4),
                safety_gate.SF1StepInput(telemetry_time_s=0.2, human_pause=True, manual_override=True, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.3, reset_request=True, proposed_yaw_rps=-0.2),
                safety_gate.SF1StepInput(telemetry_time_s=0.4, reset_request=True),
            ],
            # Geofence (including 1e-9 boundary), obstacle clearance, tilt limit
            [
                safety_gate.SF1StepInput(arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.1, x_m=-9.0, y_m=0.0),
                safety_gate.SF1StepInput(telemetry_time_s=0.2, x_m=-9.01, y_m=0.0),
                safety_gate.SF1StepInput(telemetry_time_s=0.22, x_m=-9.15 - 5e-10, y_m=0.0),
                safety_gate.SF1StepInput(telemetry_time_s=0.25, x_m=-9.16, y_m=0.0),
                safety_gate.SF1StepInput(telemetry_time_s=0.3, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.4, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.5, x_m=2.50, y_m=0.0),
                safety_gate.SF1StepInput(telemetry_time_s=0.6, x_m=2.51, y_m=0.0),
                safety_gate.SF1StepInput(telemetry_time_s=0.7, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.8, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.9, tilt_deg=15.1),
            ],
            # Poisoned telemetry, negative/NaN time, NaN/Inf/bool command, bool/NaN age,
            # 1e-12 zero-command tolerance, and chained fault/stop replacement + overlay
            [
                safety_gate.SF1StepInput(arm_request=True, proposed_linear_mps=5e-13, proposed_yaw_rps=-5e-13),
                safety_gate.SF1StepInput(telemetry_time_s=-0.1, heartbeat_age_s=-0.1, proposed_linear_mps=float("nan")),
                safety_gate.SF1StepInput(telemetry_time_s=0.2, reset_request=True, proposed_linear_mps=-5e-13),
                safety_gate.SF1StepInput(telemetry_time_s=0.3, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.4, heartbeat_age_s=True, proposed_yaw_rps=float("inf")),  # type: ignore[arg-type]
                safety_gate.SF1StepInput(telemetry_time_s=0.5, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.6, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.7, estop=True, protective_fault=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.75, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.8, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.85, x_m=99.0, y_m=0.0, tilt_deg=float("nan")),
                safety_gate.SF1StepInput(telemetry_time_s=0.9, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.95, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.0, heartbeat_age_s=float("nan"), localization_age_s=1.0),
                safety_gate.SF1StepInput(telemetry_time_s=1.05, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.1, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=float("nan")),
                safety_gate.SF1StepInput(telemetry_time_s=1.2, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.25, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=-1.0),
                safety_gate.SF1StepInput(telemetry_time_s=1.3, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.35, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.4, estop=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.45, protective_fault=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.5, human_pause=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.55, reset_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.6, arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.65, human_pause=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.7, manual_override=True),
                safety_gate.SF1StepInput(telemetry_time_s=1.75, reset_request=True),
            ],
        ]
        observed_py_reasons: set[str] = set()
        observed_states: set[str] = set()
        for seq_idx, seq in enumerate(py_sequences):
            acms_gate = safety_gate.OceSupervisoryGate(cfg)
            core_sup = acms_gate.build_safety_supervisor()
            for step_idx, inp in enumerate(seq):
                a_out = acms_gate.step(inp)
                cmd = Command(
                    inp.proposed_linear_mps if isinstance(inp.proposed_linear_mps, (int, float)) else float("nan"),  # type: ignore[arg-type]
                    inp.proposed_yaw_rps if isinstance(inp.proposed_yaw_rps, (int, float)) else float("nan"),  # type: ignore[arg-type]
                )
                tel = Telemetry(
                    stamp=float(inp.telemetry_time_s),  # type: ignore[arg-type]
                    pose=Pose(float(inp.x_m), float(inp.y_m), 0.0),
                    speed=0.0,
                    yaw_rate=0.0,
                    tilt=math.radians(float(inp.tilt_deg)),  # type: ignore[arg-type]
                )
                c_out = core_sup.update(
                    requested=cmd,
                    telemetry=tel,
                    heartbeat_age=inp.heartbeat_age_s,  # type: ignore[arg-type]
                    localization_age=inp.localization_age_s,  # type: ignore[arg-type]
                    estop=bool(inp.estop),
                    protective_fault=bool(inp.protective_fault),
                    pause=bool(inp.human_pause),
                    manual_override=bool(inp.manual_override),
                    arm_request=bool(inp.arm_request),
                    reset_request=bool(inp.reset_request),
                )
                with self.subTest(seq=seq_idx, step=step_idx):
                    self.assertEqual(a_out.state, c_out.state.value)
                    self.assertEqual(a_out.linear_mps, safety_gate._canonical_zero(c_out.command.speed))
                    self.assertEqual(a_out.yaw_rps, safety_gate._canonical_zero(c_out.command.yaw_rate))
                    core_reasons = set(c_out.reasons) - status_indicators
                    self.assertEqual(set(a_out.reasons), core_reasons)
                observed_states.add(a_out.state)
                observed_py_reasons.update(a_out.reasons)
        self.assertEqual(observed_states, set(safety_gate.SF1_STATES))
        self.assertEqual(observed_py_reasons, set(safety_gate.SF1_REASON_CODES))

        # 1b. Geofence 1e-9 IEEE-754 boundary parity (0.1 + 0.2 > 0.3 in float64)
        small_cfg = safety_gate.SF1GateConfig(
            footprint_radius_m=0.2,
            safety_margin_m=0.0,
            geofence=safety_gate.GeofenceBox(-0.3, 0.3, -0.3, 0.3),
        )
        small_gate = safety_gate.OceSupervisoryGate(small_cfg)
        small_sup = small_gate.build_safety_supervisor()
        for step_idx, inp in enumerate((
            safety_gate.SF1StepInput(arm_request=True),
            safety_gate.SF1StepInput(telemetry_time_s=0.1, x_m=0.1, y_m=0.0),
            safety_gate.SF1StepInput(telemetry_time_s=0.2, x_m=0.1 + 2e-9, y_m=0.0),
        )):
            a_out = small_gate.step(inp)
            c_out = small_sup.update(
                requested=Command(float(inp.proposed_linear_mps), float(inp.proposed_yaw_rps)),  # type: ignore[arg-type]
                telemetry=Telemetry(float(inp.telemetry_time_s), Pose(float(inp.x_m), float(inp.y_m), 0.0), 0.0, 0.0, 0.0),  # type: ignore[arg-type]
                heartbeat_age=float(inp.heartbeat_age_s),  # type: ignore[arg-type]
                localization_age=float(inp.localization_age_s),  # type: ignore[arg-type]
                arm_request=bool(inp.arm_request),
            )
            with self.subTest(small_geofence_step=step_idx):
                self.assertEqual(a_out.state, c_out.state.value)
                self.assertEqual(set(a_out.reasons), set(c_out.reasons) - status_indicators)
        self.assertEqual(small_gate.state, "fault")

        for x_val in (0.1 + 1e-9, -0.1 - 1e-9):
            ulp_gate = safety_gate.OceSupervisoryGate(small_cfg)
            ulp_sup = ulp_gate.build_safety_supervisor()
            for step_idx, inp in enumerate((
                safety_gate.SF1StepInput(arm_request=True),
                safety_gate.SF1StepInput(telemetry_time_s=0.1, x_m=x_val, y_m=0.0),
            )):
                a_out = ulp_gate.step(inp)
                c_out = ulp_sup.update(
                    requested=Command(float(inp.proposed_linear_mps), float(inp.proposed_yaw_rps)),  # type: ignore[arg-type]
                    telemetry=Telemetry(float(inp.telemetry_time_s), Pose(float(inp.x_m), float(inp.y_m), 0.0), 0.0, 0.0, 0.0),  # type: ignore[arg-type]
                    heartbeat_age=float(inp.heartbeat_age_s),  # type: ignore[arg-type]
                    localization_age=float(inp.localization_age_s),  # type: ignore[arg-type]
                    arm_request=bool(inp.arm_request),
                )
                with self.subTest(geofence_ulp_x=x_val, step=step_idx):
                    self.assertEqual(a_out.state, c_out.state.value)
                    if step_idx == 1:
                        self.assertEqual(a_out.state, "fault")
                        self.assertEqual(c_out.state, SupervisorState.FAULT)
                        self.assertEqual(a_out.reasons, ("GEOFENCE_VIOLATION",))
                        self.assertEqual(
                            tuple(r for r in c_out.reasons if r not in status_indicators),
                            ("GEOFENCE_VIOLATION",),
                        )

        # 1c. Concave GeofencePolygon lockstep parity vs SafetySupervisor + self-intersection rejection
        with self.assertRaises(ValueError):
            safety_gate.GeofencePolygon(
                vertices=((0.0, 0.0), (10.0, 10.0), (0.0, 10.0), (10.0, 0.0))
            )
        concave_poly = safety_gate.GeofencePolygon(
            vertices=((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (6.0, 10.0), (6.0, 4.0), (4.0, 4.0), (4.0, 10.0), (0.0, 10.0))
        )
        poly_cfg = safety_gate.SF1GateConfig(
            footprint_radius_m=0.80,
            safety_margin_m=0.20,
            geofence=concave_poly,
        )
        poly_gate = safety_gate.OceSupervisoryGate(poly_cfg)
        poly_sup = poly_gate.build_safety_supervisor()
        for step_idx, inp in enumerate((
            safety_gate.SF1StepInput(arm_request=True, x_m=2.0, y_m=2.0),
            safety_gate.SF1StepInput(telemetry_time_s=0.1, x_m=2.0, y_m=6.0),  # inside left wing
            safety_gate.SF1StepInput(telemetry_time_s=0.2, x_m=5.0, y_m=2.0),  # inside bottom bridge (2 m clearance)
            safety_gate.SF1StepInput(telemetry_time_s=0.3, x_m=5.0, y_m=7.0),  # inside concave notch (outside polygon!)
            safety_gate.SF1StepInput(telemetry_time_s=0.4, x_m=2.0, y_m=2.0, reset_request=True),
            safety_gate.SF1StepInput(telemetry_time_s=0.5, x_m=2.0, y_m=2.0, arm_request=True),
            safety_gate.SF1StepInput(telemetry_time_s=0.6, x_m=3.20, y_m=6.0),  # exact 0.80 m boundary to notch wall at x=4 -> inside
            safety_gate.SF1StepInput(telemetry_time_s=0.7, x_m=3.21, y_m=6.0),  # 0.79 m < 0.80 m footprint_radius -> GEOFENCE_VIOLATION
        )):
            a_out = poly_gate.step(inp)
            c_out = poly_sup.update(
                requested=Command(float(inp.proposed_linear_mps), float(inp.proposed_yaw_rps)),
                telemetry=Telemetry(float(inp.telemetry_time_s), Pose(float(inp.x_m), float(inp.y_m), 0.0), 0.0, 0.0, 0.0),
                heartbeat_age=float(inp.heartbeat_age_s),
                localization_age=float(inp.localization_age_s),
                arm_request=bool(inp.arm_request),
                reset_request=bool(inp.reset_request),
            )
            with self.subTest(concave_step=step_idx):
                self.assertEqual(a_out.state, c_out.state.value)
                self.assertEqual(set(a_out.reasons), set(c_out.reasons) - status_indicators)
        self.assertEqual(poly_gate.state, "fault")

    def test_sf1_3way_cpp17_lockstep_against_command_gate_hpp(self) -> None:
        """3-way C++17 lockstep against firmware/ctl01/command_gate.hpp (all 4 states, 14 C++ reasons)."""
        status_indicators = {Reason.DISABLED.value, Reason.ARMED.value, Reason.OK.value}
        cfg = safety_gate.SF1GateConfig(
            heartbeat_timeout_s=0.30,
            localization_timeout_s=0.30,
            max_linear_mps=0.80,
            max_yaw_rps=0.90,
            max_tilt_deg=15.0,
            footprint_radius_m=0.85,
            safety_margin_m=0.15,
            geofence=safety_gate.GeofenceBox(-10.0, 10.0, -10.0, 10.0),
            obstacles=(safety_gate.CircularObstacle(4.0, 0.0, 0.50),),
        )
        cxx = os.environ.get("CXX", "g++")
        if shutil.which(cxx) is None:
            self.skipTest(f"C++17 compiler {cxx!r} unavailable")

        cpp_sequences = [
            [
                {"speed": 0.5, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.2, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.4, "yaw": -0.3, "hb": 0.30, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 2.0, "yaw": -2.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.4, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 1, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.4, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.1, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.3, "yaw": 0.0, "hb": 0.301, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 1, "mo": 1, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.10, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
            ],
            [
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.4, "yaw": 0.0, "hb": 0.0, "estop": 1, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 1, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 1, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.4, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 1, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": "nan", "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                # Invalid yaw (NaN / Inf) and STOPPED -> FAULT escalation
                {"speed": 0.1, "yaw": "nan", "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.1, "yaw": "inf", "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.2, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 1, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 1, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.2, "yaw": 0.0, "hb": -0.1, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.2, "yaw": 0.0, "hb": "inf", "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                # 1e-12 zero-command tolerance on arm & reset + chained fault/stop + overlay
                {"speed": 5e-13, "yaw": -5e-13, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.2, "yaw": 0.0, "hb": 0.0, "estop": 1, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 1, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 1, "mo": 0, "arm": 0, "reset": 0},
                {"speed": -5e-13, "yaw": 5e-13, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 1, "mo": 0, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 1, "arm": 0, "reset": 0},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 1},
                {"speed": 0.0, "yaw": 0.0, "hb": 0.0, "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 1, "reset": 0},
                {"speed": 0.2, "yaw": 0.0, "hb": "nan", "estop": 0, "pf": 0, "pause": 0, "mo": 0, "arm": 0, "reset": 0},
            ],
        ]

        cpp_src = r"""
#include "command_gate.hpp"
#include <cmath>
#include <iostream>
#include <sstream>
#include <string>

using namespace oce::ctl01;

static std::string state_name(State s) {
  switch (s) {
    case State::disabled: return "disabled";
    case State::armed: return "armed";
    case State::stopped: return "stopped";
    case State::fault: return "fault";
  }
  return "unknown";
}

static std::string reason_name(Reason r) {
  switch (r) {
    case Reason::disabled: return "DISABLED";
    case Reason::armed: return "ARMED";
    case Reason::ok: return "OK";
    case Reason::estop: return "ESTOP";
    case Reason::protective_fault: return "PROTECTIVE_FAULT";
    case Reason::human_pause: return "HUMAN_PAUSE";
    case Reason::manual_override: return "MANUAL_OVERRIDE";
    case Reason::stale_heartbeat: return "STALE_HEARTBEAT";
    case Reason::invalid_command: return "INVALID_COMMAND";
    case Reason::arm_requires_zero: return "ARM_REQUIRES_ZERO";
    case Reason::reset_requires_zero: return "RESET_REQUIRES_ZERO";
    case Reason::reset_cause_active: return "RESET_CAUSE_ACTIVE";
    case Reason::reset_complete: return "RESET_COMPLETE";
    case Reason::command_saturated: return "COMMAND_SATURATED";
  }
  return "UNKNOWN";
}

static double parse_dbl(const std::string& tok) {
  if (tok == "nan") return std::numeric_limits<double>::quiet_NaN();
  if (tok == "inf") return std::numeric_limits<double>::infinity();
  if (tok == "-inf") return -std::numeric_limits<double>::infinity();
  return std::stod(tok);
}

int main() {
  std::string line;
  CommandGate gate(Limits{0.8, 0.9, 0.3});
  while (std::getline(std::cin, line)) {
    if (line == "RESET_GATE") {
      gate = CommandGate(Limits{0.8, 0.9, 0.3});
      continue;
    }
    std::istringstream iss(line);
    std::string sp_s, yw_s, hb_s;
    int estop, pf, pause, mo, arm, reset;
    if (!(iss >> sp_s >> yw_s >> hb_s >> estop >> pf >> pause >> mo >> arm >> reset)) continue;
    Inputs inp;
    inp.requested = Command{parse_dbl(sp_s), parse_dbl(yw_s)};
    inp.heartbeat_age_s = parse_dbl(hb_s);
    inp.estop = estop != 0;
    inp.protective_fault = pf != 0;
    inp.pause = pause != 0;
    inp.manual_override = mo != 0;
    inp.arm_request = arm != 0;
    inp.reset_request = reset != 0;
    Decision dec = gate.update(inp);
    std::cout << state_name(dec.state) << "|" << dec.command.speed_mps << "|" << dec.command.yaw_rate_rps << "|";
    for (size_t i = 0; i < dec.reasons.size(); ++i) {
      if (i > 0) std::cout << ",";
      std::cout << reason_name(dec.reasons[i]);
    }
    std::cout << "\n";
  }
  return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_path = tmp_dir / "lockstep_bridge.cpp"
            bin_path = tmp_dir / "lockstep_bridge"
            src_path.write_text(cpp_src, encoding="utf-8")
            subprocess.run(
                [cxx, "-std=c++17", "-I", str(ROOT / "firmware/ctl01"), str(src_path), "-o", str(bin_path)],
                check=True,
                capture_output=True,
                text=True,
            )
            stdin_lines: list[str] = []
            for seq_idx, seq in enumerate(cpp_sequences):
                if seq_idx > 0:
                    stdin_lines.append("RESET_GATE")
                for step in seq:
                    stdin_lines.append(
                        f"{step['speed']} {step['yaw']} {step['hb']} "
                        f"{step['estop']} {step['pf']} {step['pause']} {step['mo']} {step['arm']} {step['reset']}"
                    )
            proc = subprocess.run(
                [str(bin_path)],
                input="\n".join(stdin_lines) + "\n",
                capture_output=True,
                text=True,
                check=True,
            )
            cpp_outputs = [line.strip() for line in proc.stdout.splitlines() if line.strip()]

        all_steps = [step for seq in cpp_sequences for step in seq]
        self.assertEqual(len(cpp_outputs), len(all_steps))

        observed_cpp_reasons: set[str] = set()
        cursor = 0
        for seq_idx, seq in enumerate(cpp_sequences):
            acms_gate = safety_gate.OceSupervisoryGate(cfg)
            core_sup = acms_gate.build_safety_supervisor()
            for step_idx, step in enumerate(seq):
                speed = float(step["speed"])
                yaw = float(step["yaw"])
                hb = float(step["hb"])
                a_out = acms_gate.step(
                    safety_gate.SF1StepInput(
                        telemetry_time_s=0.1,
                        heartbeat_age_s=hb,
                        localization_age_s=0.0,
                        proposed_linear_mps=speed,
                        proposed_yaw_rps=yaw,
                        estop=bool(step["estop"]),
                        protective_fault=bool(step["pf"]),
                        human_pause=bool(step["pause"]),
                        manual_override=bool(step["mo"]),
                        arm_request=bool(step["arm"]),
                        reset_request=bool(step["reset"]),
                    )
                )
                c_out = core_sup.update(
                    requested=Command(speed, yaw),
                    telemetry=Telemetry(0.1, Pose(0.0, 0.0, 0.0), 0.0, 0.0, 0.0),
                    heartbeat_age=hb,
                    localization_age=0.0,
                    estop=bool(step["estop"]),
                    protective_fault=bool(step["pf"]),
                    pause=bool(step["pause"]),
                    manual_override=bool(step["mo"]),
                    arm_request=bool(step["arm"]),
                    reset_request=bool(step["reset"]),
                )
                cpp_state, cpp_sp, cpp_yw, cpp_r_str = cpp_outputs[cursor].split("|")
                cursor += 1
                cpp_reasons_raw = set(cpp_r_str.split(",")) if cpp_r_str else set()
                observed_cpp_reasons.update(cpp_reasons_raw)
                # Map C++17 host invalid_command (when heartbeat_age is poisoned) cleanly against Python INVALID_TELEMETRY
                cpp_norm = set(cpp_reasons_raw) - status_indicators
                py_norm = set(a_out.reasons)
                if not (math.isfinite(hb) and hb >= 0.0) and "INVALID_TELEMETRY" in py_norm:
                    py_norm = (py_norm - {"INVALID_TELEMETRY"}) | {"INVALID_COMMAND"}
                core_norm = set(c_out.reasons) - status_indicators
                if not (math.isfinite(hb) and hb >= 0.0) and "INVALID_TELEMETRY" in core_norm:
                    core_norm = (core_norm - {"INVALID_TELEMETRY"}) | {"INVALID_COMMAND"}
                with self.subTest(cpp_seq=seq_idx, step=step_idx):
                    self.assertEqual(a_out.state, cpp_state)
                    self.assertEqual(c_out.state.value, cpp_state)
                    self.assertAlmostEqual(a_out.linear_mps, float(cpp_sp), places=9)
                    self.assertAlmostEqual(a_out.yaw_rps, float(cpp_yw), places=9)
                    self.assertAlmostEqual(safety_gate._canonical_zero(c_out.command.speed), float(cpp_sp), places=9)
                    self.assertAlmostEqual(safety_gate._canonical_zero(c_out.command.yaw_rate), float(cpp_yw), places=9)
                    self.assertEqual(py_norm, cpp_norm)
                    self.assertEqual(core_norm, cpp_norm)
        # Reason::armed is set at arming transition and overwritten to Reason::ok before return
        # in both command_gate.hpp and SafetySupervisor, so 13 of 14 enum variants are emitted.
        expected_cpp_reasons = {
            "DISABLED", "OK", "ESTOP", "PROTECTIVE_FAULT", "HUMAN_PAUSE",
            "MANUAL_OVERRIDE", "STALE_HEARTBEAT", "INVALID_COMMAND", "ARM_REQUIRES_ZERO",
            "RESET_REQUIRES_ZERO", "RESET_CAUSE_ACTIVE", "RESET_COMPLETE", "COMMAND_SATURATED",
        }
        self.assertEqual(observed_cpp_reasons, expected_cpp_reasons)

    def test_signed_command_envelope_verifier_acms_if016_cy17_cy23(self) -> None:
        secret = b"unit-test-secret"
        v = safety_gate.ControllerCommandVerifier(device_id="ctl-01", shared_secret=secret)
        perm = safety_gate.ControllerPermissives(
            monotonic_time_s=12.0,
            active_lease_id="L1",
            active_lease_expiry_s=12.0,
            active_epoch_id="EP2-1",
            health_ok=True,
            health_age_s=0.1,
            calibration_valid=True,
            calibration_expiry_s=100.0,
            sf0_inhibit_active=False,
            sf1_state="armed",
        )
        env1 = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=1, linear_mps=0.5, yaw_rps=0.1, payload_kg=300.0,
        )
        res1 = v.verify(env1, perm)
        self.assertTrue(res1.accepted)
        self.assertEqual(res1.command_linear_mps, 0.5)
        self.assertEqual(res1.command_yaw_rps, 0.1)
        res1_dict = res1.as_dict()
        self.assertEqual(res1_dict["device_id"], "ctl-01")
        self.assertEqual(res1_dict["signer_id"], "acms-orchestrator-sim")
        self.assertEqual(res1_dict["lease_id"], "L1")
        self.assertEqual(res1_dict["epoch_id"], "EP2-1")
        self.assertEqual(res1_dict["sequence"], 1)
        self.assertNotIn("signature_hex", res1_dict)
        self.assertNotIn("shared_secret", res1_dict)

        res_replay = v.verify(env1, perm)
        self.assertFalse(res_replay.accepted)
        self.assertIn("REPLAYED_OR_NONMONOTONIC_SEQUENCE", res_replay.rejection_reasons)

        env_bool_seq = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=True, linear_mps=0.2, yaw_rps=0.0,  # type: ignore[arg-type]
        )
        res_bool_seq = v.verify(env_bool_seq, perm)
        self.assertFalse(res_bool_seq.accepted)
        self.assertIn("REPLAYED_OR_NONMONOTONIC_SEQUENCE", res_bool_seq.rejection_reasons)
        self.assertIsNone(res_bool_seq.sequence)

        env2 = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=2, linear_mps=0.5, yaw_rps=0.0,
        )
        res_sf0 = v.verify(env2, replace(perm, sf0_inhibit_active=True))
        self.assertFalse(res_sf0.accepted)
        self.assertIn("SF0_PROTECTIVE_INHIBIT", res_sf0.rejection_reasons)
        self.assertEqual(res_sf0.command_linear_mps, 0.0)
        self.assertEqual(res_sf0.sequence, 2)
        self.assertEqual(v.last_accepted_sequence, 1)

        # Separate monotonic-clock verifier for lease expiry (12.01 > 12.0) and clock rollback (11.99 < 12.01)
        v_clock = safety_gate.ControllerCommandVerifier(device_id="ctl-01", shared_secret=secret)
        self.assertTrue(v_clock.verify(env1, replace(perm, monotonic_time_s=10.0)).accepted)
        self.assertTrue(v_clock.verify(env2, replace(perm, monotonic_time_s=12.0)).accepted)
        env3 = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=999.0,
            epoch_id="EP2-1", sequence=3, linear_mps=0.4, yaw_rps=0.0,
        )
        res_exp = v_clock.verify(env3, replace(perm, monotonic_time_s=12.01))
        self.assertFalse(res_exp.accepted)
        self.assertIn("LEASE_EXPIRED", res_exp.rejection_reasons)
        res_rollback = v_clock.verify(env3, replace(perm, monotonic_time_s=11.99))
        self.assertFalse(res_rollback.accepted)
        self.assertIn("INVALID_MONOTONIC_TIME", res_rollback.rejection_reasons)

        for bad_h_age in (-0.1, True, float("nan"), 10**400, 1.5):
            res_bh = v.verify(env2, replace(perm, health_age_s=bad_h_age))  # type: ignore[arg-type]
            self.assertFalse(res_bh.accepted)
            self.assertIn("HEALTH_DOWN_OR_STALE", res_bh.rejection_reasons)
        for bad_h_ok in (False, None):
            res_ho = v.verify(env2, replace(perm, health_ok=bad_h_ok))  # type: ignore[arg-type]
            self.assertFalse(res_ho.accepted)
            self.assertIn("HEALTH_DOWN_OR_STALE", res_ho.rejection_reasons)

        for bad_cal in (False, None):
            res_cal = v.verify(env2, replace(perm, calibration_valid=bad_cal))  # type: ignore[arg-type]
            self.assertFalse(res_cal.accepted)
            self.assertIn("CALIBRATION_EXPIRED", res_cal.rejection_reasons)

        for bad_kw in (
            {"linear_mps": 0.81, "yaw_rps": 0.0, "payload_kg": 0.0},
            {"linear_mps": 0.0, "yaw_rps": -0.81, "payload_kg": 0.0},
            {"linear_mps": 0.2, "yaw_rps": 0.0, "payload_kg": -1.0},
            {"linear_mps": 0.2, "yaw_rps": 0.0, "payload_kg": 500.1},
        ):
            env_kin = safety_gate.sign_command_envelope(
                shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
                epoch_id="EP2-1", sequence=2, **bad_kw,
            )
            res_kin = v.verify(env_kin, perm)
            self.assertFalse(res_kin.accepted)
            self.assertIn("KINEMATIC_ENVELOPE_VIOLATION", res_kin.rejection_reasons)

        with self.assertRaises(ValueError):
            safety_gate.sign_command_envelope(
                shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=float("nan"),
                epoch_id="EP2-1", sequence=2, linear_mps=0.2, yaw_rps=0.0,
            )
        overflow_env = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=2, linear_mps=10**400, yaw_rps=0.0,  # type: ignore[arg-type]
        )
        res_overflow = v.verify(overflow_env, perm)
        self.assertFalse(res_overflow.accepted)
        self.assertEqual(res_overflow.rejection_reasons, ("KINEMATIC_ENVELOPE_VIOLATION",))

        nonascii_env = safety_gate.SignedCommandEnvelope(
            "ctl-01", "L1", 12.0, "EP2-1", 2, 0.2, 0.0, 0.0, "acms-orchestrator-sim", "caf\u00e9deadbeef"
        )
        res_nonascii = v.verify(nonascii_env, perm)
        self.assertFalse(res_nonascii.accepted)
        self.assertEqual(res_nonascii.rejection_reasons, ("INVALID_SIGNATURE",))

        wrong_sig_env = safety_gate.sign_command_envelope(
            shared_secret=b"other-secret", device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=2, linear_mps=0.2, yaw_rps=0.0,
        )
        res_wrong_sig = v.verify(wrong_sig_env, perm)
        self.assertFalse(res_wrong_sig.accepted)
        self.assertEqual(res_wrong_sig.rejection_reasons, ("INVALID_SIGNATURE",))

        wrong_dev_env = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-99", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=2, linear_mps=0.2, yaw_rps=0.0,
        )
        res_wrong_dev = v.verify(wrong_dev_env, perm)
        self.assertFalse(res_wrong_dev.accepted)
        self.assertIn("WRONG_DEVICE_ID", res_wrong_dev.rejection_reasons)

        blank_signer_env = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=2, linear_mps=0.2, yaw_rps=0.0, signer_id="   ",
        )
        res_blank_signer = v.verify(blank_signer_env, perm)
        self.assertFalse(res_blank_signer.accepted)
        self.assertEqual(res_blank_signer.rejection_reasons, ("INVALID_SIGNER",))

        for field_name, bad_val, expected_code in (
            ("monotonic_time_s", float("nan"), "INVALID_MONOTONIC_TIME"),
            ("monotonic_time_s", -0.1, "INVALID_MONOTONIC_TIME"),
            ("monotonic_time_s", True, "INVALID_MONOTONIC_TIME"),
            ("monotonic_time_s", 10**400, "INVALID_MONOTONIC_TIME"),
            ("active_lease_expiry_s", float("nan"), "LEASE_EXPIRED"),
            ("calibration_expiry_s", float("nan"), "CALIBRATION_EXPIRED"),
            ("max_health_age_s", float("nan"), "HEALTH_DOWN_OR_STALE"),
            ("active_lease_id", "", "LEASE_ID_MISMATCH"),
            ("active_epoch_id", "", "STALE_EPOCH"),
            ("sf1_state", "disabled", "SF1_NOT_ARMED"),
            ("sf1_state", "stopped", "SF1_NOT_ARMED"),
            ("sf1_state", "fault", "SF1_NOT_ARMED"),
            ("sf1_state", "custom_untrusted", "SF1_NOT_ARMED"),
        ):
            with self.subTest(field=field_name, bad_val=repr(bad_val)):
                p_bad = replace(perm, **{field_name: bad_val})  # type: ignore[arg-type]
                res_bad = v.verify(env2, p_bad)
                self.assertFalse(res_bad.accepted)
                self.assertIn(expected_code, res_bad.rejection_reasons)

        bad_sig_env = safety_gate.SignedCommandEnvelope(
            "ctl-01", "L1", 12.0, "EP2-1", 2, 0.2, 0.0, 0.0, "s", 12345  # type: ignore[arg-type]
        )
        res_bs = v.verify(bad_sig_env, perm)
        self.assertFalse(res_bs.accepted)
        self.assertIn("UNSIGNED_COMMAND", res_bs.rejection_reasons)

        v_strict = safety_gate.ControllerCommandVerifier(
            device_id="ctl-01", shared_secret=secret, allowed_signers={"trusted-orch"}
        )
        env_unauth = safety_gate.sign_command_envelope(
            shared_secret=secret, device_id="ctl-01", lease_id="L1", lease_expiry_s=12.0,
            epoch_id="EP2-1", sequence=1, linear_mps=0.2, yaw_rps=0.0, signer_id="rogue-planner",
        )
        res_unauth = v_strict.verify(env_unauth, perm)
        self.assertFalse(res_unauth.accepted)
        self.assertIn("UNAUTHORIZED_SIGNER", res_unauth.rejection_reasons)

    def test_downhill_stopping_physics_and_t4_suite(self) -> None:
        for v_test in (0.60, 4.0 / 3.6, 6.0 / 3.6):
            env_test = safety_gate.compute_stopping_envelope(
                speed_mps=v_test, response_s=0.10, brake_decel_mps2=3.0, grade_fraction=0.15, usable_clearance_m=1.20
            )
            g_sin = safety_gate.GRAVITY_MPS2 * (0.15 / math.hypot(1.0, 0.15))
            expected_d = v_test * 0.10 + (v_test * v_test) / (2.0 * (3.0 - g_sin))
            self.assertEqual(env_test["stopping_distance_m"], round(expected_d, 6))

        env = safety_gate.compute_stopping_envelope(
            speed_mps=1.5, response_s=0.10, brake_decel_mps2=3.0, grade_fraction=0.15, usable_clearance_m=1.20
        )
        v_cap = float(env["odd_speed_cap_mps"])
        at_cap = safety_gate.compute_stopping_envelope(
            speed_mps=v_cap, response_s=0.10, brake_decel_mps2=3.0, grade_fraction=0.15, usable_clearance_m=1.20
        )
        self.assertAlmostEqual(float(at_cap["stopping_distance_m"]), 1.20, places=3)

        runaway = safety_gate.compute_stopping_envelope(
            speed_mps=0.80, response_s=0.10, brake_decel_mps2=1.40, grade_fraction=0.15
        )
        self.assertTrue(runaway["runaway"])
        self.assertIsNone(runaway["stopping_distance_m"])
        self.assertEqual(runaway["odd_speed_cap_mps"], 0.0)
        self.assertFalse(runaway["passes_release_rule"])

        for bad_kwargs in (
            {"speed_mps": -0.1, "response_s": 0.10, "brake_decel_mps2": 3.0, "grade_fraction": 0.15},
            {"speed_mps": float("nan"), "response_s": 0.10, "brake_decel_mps2": 3.0, "grade_fraction": 0.15},
            {"speed_mps": 0.5, "response_s": float("inf"), "brake_decel_mps2": 3.0, "grade_fraction": 0.15},
            {"speed_mps": 10**400, "response_s": 0.10, "brake_decel_mps2": 3.0, "grade_fraction": 0.15},
            {"speed_mps": True, "response_s": 0.10, "brake_decel_mps2": 3.0, "grade_fraction": 0.15},
        ):
            with self.assertRaises(ValueError):
                safety_gate.compute_stopping_envelope(**bad_kwargs)
        slow_resp = safety_gate.compute_stopping_envelope(
            speed_mps=0.3, response_s=0.12, brake_decel_mps2=3.0, grade_fraction=0.0
        )
        self.assertTrue(slow_resp["response_time_exceeded"])
        self.assertFalse(slow_resp["passes_release_rule"])

        custom_di = {
            "parameters": [
                {"id": "DI-MASS-001", "value": 2500.0},
                {"id": "DI-ROC-001", "value": 600.0},
                {"id": "DI-SPD-001", "value": 5.4},
            ]
        }
        p2_custom = safety_gate.run_pillar2_analysis(oce_inputs=custom_di)
        custom_profs = {p["id"]: p for p in p2_custom["fleet_stopping_and_safe_state"]["fleet_profiles"]}
        self.assertEqual(custom_profs["OCE-CTL-01-SIM"]["mass_kg"], 3100.0)
        self.assertAlmostEqual(float(custom_profs["OCE-CTL-01-MANUAL"]["speed_mps"]), 1.5, places=6)
        self.assertEqual(p2_custom["fleet_stopping_and_safe_state"]["safe_state_mechanics"]["loaded_ctl01_mass_kg"], 3100.0)
        self.assertEqual(p2_custom["fleet_stopping_and_safe_state"]["safe_state_mechanics"]["modes"][1]["suspended_load_kg"], 600.0)
        custom_t4_08 = next(s for s in p2_custom["t4_fault_injection_suite"]["scenarios"] if s["id"] == "T4-08")
        self.assertAlmostEqual(
            float(custom_t4_08["physics_or_cyber_notes"]["ctl01_manual_1_67mps_15pct_a3"]["speed_mps"]),
            1.5,
            places=6,
        )

        p2 = safety_gate.run_pillar2_analysis()
        self.assertEqual(p2["verdict"], "DOES NOT SERVE")
        self.assertTrue(p2["sf1_contract"]["sf1_parity_verified"])
        modes = {m["mode"]: m for m in p2["fleet_stopping_and_safe_state"]["safe_state_mechanics"]["modes"]}
        self.assertFalse(modes["torque_off_only"]["safe_state_achieved"])
        self.assertFalse(modes["hydraulic_deenergize_only"]["safe_state_achieved"])
        self.assertTrue(modes["independent_sf0_spring_brake_and_mechanical_hold"]["safe_state_achieved"])

        suite = p2["t4_fault_injection_suite"]
        self.assertEqual(suite["scenario_count"], 8)
        self.assertTrue(suite["all_fail_closed"])
        expected_telemetry_keys = {
            "telemetry_time_s", "heartbeat_age_s", "localization_age_s", "x_m", "y_m", "tilt_deg",
            "proposed_linear_mps", "proposed_yaw_rps", "estop", "protective_fault",
            "human_pause", "manual_override", "arm_request", "reset_request",
        }
        expected_t4_07_reasons = {
            "unsigned_envelope": ("UNSIGNED_COMMAND",),
            "forged_wrong_key": ("INVALID_SIGNATURE",),
            "wrong_device_id": ("WRONG_DEVICE_ID",),
            "stale_epoch": ("STALE_EPOCH",),
            "expired_lease": ("LEASE_EXPIRED",),
            "replayed_sequence": ("REPLAYED_OR_NONMONOTONIC_SEQUENCE",),
            "overspeed_envelope": ("KINEMATIC_ENVELOPE_VIOLATION",),
            "health_service_down": ("HEALTH_DOWN_OR_STALE",),
            "calibration_expired": ("CALIBRATION_EXPIRED",),
            "compromised_valid_sig_under_sf0_inhibit": ("SF0_PROTECTIVE_INHIBIT", "SF1_NOT_ARMED"),
        }
        for sc in suite["scenarios"]:
            self.assertTrue(sc["fail_closed_verified"], sc["id"])
            if sc["id"] == "T4-07":
                self.assertIsNone(sc["reset_requires_zero_and_enters_disabled"])
                attacks = {ac["case"]: ac for ac in sc["attack_cases"]}
                self.assertEqual(set(attacks.keys()), set(expected_t4_07_reasons.keys()))
                for case_name, exp_reasons in expected_t4_07_reasons.items():
                    ac = attacks[case_name]
                    self.assertFalse(ac["accepted"], case_name)
                    self.assertEqual(ac["command_linear_mps"], 0.0, case_name)
                    self.assertEqual(ac["command_yaw_rps"], 0.0, case_name)
                    self.assertEqual(tuple(ac["rejection_reasons"]), exp_reasons, case_name)
            else:
                self.assertTrue(sc["reset_requires_zero_and_enters_disabled"], sc["id"])
                for step in sc["trace"]:
                    self.assertTrue(expected_telemetry_keys <= set(step["input_summary"].keys()), sc["id"])
                if sc["id"] == "T4-06":
                    blind_step = next(st for st in sc["trace"] if st["label"] == "dust_blinding_nan_localization")
                    self.assertIsNone(blind_step["input_summary"]["localization_age_s"])


class Pillar3PinchCoordinationTests(unittest.TestCase):
    def test_m2_geometry_and_turn_prohibition_in_pinch_and_terminal(self) -> None:
        geom = pinch_coordination.compute_geometry_metrics()
        self.assertAlmostEqual(geom["m2_exact_diagonal_m"], math.hypot(1.10, 0.70), places=5)
        self.assertAlmostEqual(geom["pinch_diagonal_margin_exact_mm"], 46.16, places=2)
        self.assertEqual(geom["pinch_straight_lateral_margin_per_side_mm"], 325.0)
        self.assertEqual(geom["parked_m2_clear_width_in_primary_m"], 1.10)
        self.assertTrue(
            {"primary", "refuge_bay", "passing_bay", "terminal_alcove", "pinch_obstruction", "pinch_centerline_y_m"}
            <= set(geom["corridor_layout"].keys())
        )

        self.assertAlmostEqual(pinch_coordination.obb_wall_clearance_m(7.0, 2.60, 0.0), -0.10, places=5)
        self.assertAlmostEqual(pinch_coordination.obb_wall_clearance_m(7.0, 2.175, 0.0), 0.325, places=5)
        self.assertFalse(pinch_coordination._is_finite_number(10**400))

        nodes, _ = pinch_coordination.build_t10_gallery_network()
        for bad_node in ("PINCH_MID", "TERMINAL_ALCOVE"):
            ok_straight, _ = pinch_coordination.validate_turn_allowed(nodes[bad_node], 0.0)
            ok_turn, reason = pinch_coordination.validate_turn_allowed(nodes[bad_node], 15.0)
            self.assertTrue(ok_straight, bad_node)
            self.assertFalse(ok_turn, bad_node)
            self.assertIn("TURN_PROHIBITED", reason)
        for turn_node in ("NORTH_BAY", "PINCH_NORTH", "PASSING_BAY", "PINCH_SOUTH", "SOUTH_BAY", "REFUGE_BAY"):
            ok_turn, _ = pinch_coordination.validate_turn_allowed(nodes[turn_node], 90.0)
            self.assertTrue(ok_turn, turn_node)

    def test_arbiter_reservations_lease_bounds_and_deadlock_detector(self) -> None:
        lease = pinch_coordination.MachineLease("M2-A", "L-001", granted_s=5.0, expiry_s=7.0, active=True)
        self.assertFalse(lease.is_expired(5.0))
        self.assertFalse(lease.is_expired(7.0))
        self.assertEqual(lease.remaining_s(6.25), 0.75)
        for bad_now in (float("nan"), float("inf"), -float("inf"), True, 4.99, 7.01):
            with self.subTest(bad_now=bad_now):
                self.assertTrue(lease.is_expired(bad_now))  # type: ignore[arg-type]
                self.assertEqual(lease.remaining_s(bad_now), 0.0)  # type: ignore[arg-type]

        arb = pinch_coordination.LaneGraphArbiter()
        ok1, _, _ = arb.reserve_window(resource_id="PINCH_MID", machine_id="M2-A", start_s=0.0, end_s=10.0)
        ok_overlap, reason, _ = arb.reserve_window(resource_id="PINCH_MID", machine_id="M2-B", start_s=9.5, end_s=15.0)
        ok_after, _, _ = arb.reserve_window(resource_id="PINCH_MID", machine_id="M2-B", start_s=10.0, end_s=15.0)
        self.assertTrue(ok1)
        self.assertFalse(ok_overlap)
        self.assertIn("CONFLICT", reason)
        self.assertTrue(ok_after)

        ok_unk1, reason_unk1, _ = arb.reserve_window(resource_id="PINCH_MID", machine_id="ROGUE", start_s=20.0, end_s=25.0)
        self.assertFalse(ok_unk1)
        self.assertIn("UNKNOWN_MACHINE", reason_unk1)
        ok_unk2, reason_unk2, _ = arb.reserve_ordered_resources(
            resource_ids=["PINCH_NORTH"], machine_id="ROGUE", start_s=20.0, end_s=25.0
        )
        self.assertFalse(ok_unk2)
        self.assertIn("UNKNOWN_MACHINE", reason_unk2)
        with self.assertRaisesRegex(ValueError, "unknown machine_id"):
            arb.grant_lease("ROGUE", 0.0)

        pre_count = len(arb.reservations)
        ok_ord, _, granted = arb.reserve_ordered_resources(
            resource_ids=["PINCH_NORTH", "PINCH_MID"], machine_id="M2-B", start_s=5.0, end_s=8.0
        )
        self.assertFalse(ok_ord)
        self.assertEqual(granted, [])
        self.assertEqual(len(arb.reservations), pre_count)

        with self.assertRaises(ValueError):
            arb.grant_lease("M2-A", 0.0, ttl_s=2.5)
        with self.assertRaises(ValueError):
            arb.grant_lease("M2-A", 0.0, ttl_s=0.0)

        arb_latch = pinch_coordination.LaneGraphArbiter()
        machines = {
            "M2-A": pinch_coordination.MachineRuntimeState("M2-A", "M2", 4.0, 2.4, 0.0, "PINCH_NORTH"),
            "M2-B": pinch_coordination.MachineRuntimeState("M2-B", "M2", 10.0, 2.4, 180.0, "PINCH_SOUTH"),
        }
        ok_clk, latched_clk = arb_latch.check_leases_and_latch(float("nan"), machines)
        self.assertFalse(ok_clk)
        self.assertEqual(latched_clk, ["M2-A", "M2-B"])
        self.assertEqual(arb_latch.dual_stop_reason, "INVALID_CLOCK")
        self.assertEqual(arb_latch.sf0_latched_machines, {"M2-A", "M2-B"})

        self.assertEqual(
            arb_latch.release_dual_stop(now_s=1.0, machines=machines, reset_verified=False),
            (False, "RESET_NOT_VERIFIED"),
        )
        self.assertEqual(
            arb_latch.release_dual_stop(now_s=float("nan"), machines=machines, reset_verified=True),
            (False, "INVALID_CLOCK"),
        )
        self.assertEqual(
            arb_latch.release_dual_stop(now_s=1.0, machines=machines, reset_verified=True, release_machines=()),
            (False, "EMPTY_RELEASE_SET"),
        )
        self.assertEqual(
            arb_latch.release_dual_stop(now_s=1.0, machines=machines, reset_verified=True, release_machines=("NOPE",)),
            (False, "UNKNOWN_MACHINE(NOPE)"),
        )
        machines["M2-A"].speed_mps = float("nan")
        self.assertEqual(
            arb_latch.release_dual_stop(now_s=1.0, machines=machines, reset_verified=True, release_machines=("M2-A",)),
            (False, "MACHINE_NOT_STATIONARY(M2-A)"),
        )
        machines["M2-A"].speed_mps = 0.0
        machines["M2-A"].arm_secured = False
        self.assertEqual(
            arb_latch.release_dual_stop(now_s=1.0, machines=machines, reset_verified=True, release_machines=("M2-A",)),
            (False, "ARM_NOT_SECURED(M2-A)"),
        )
        machines["M2-A"].arm_secured = True

        ok_rel_a, _ = arb_latch.release_dual_stop(
            now_s=2.0, machines=machines, reset_verified=True, release_machines=("M2-A",)
        )
        self.assertTrue(ok_rel_a)
        self.assertEqual(arb_latch.sf0_latched_machines, {"M2-B"})
        self.assertTrue(arb_latch.dual_stop_latched)
        self.assertTrue(arb_latch.grant_lease("M2-A", 2.0).active)
        self.assertTrue(arb_latch.reserve_window(resource_id="PINCH_MID", machine_id="M2-A", start_s=2.0, end_s=5.0)[0])
        self.assertFalse(arb_latch.grant_lease("M2-B", 2.0).active)
        self.assertFalse(arb_latch.reserve_window(resource_id="PINCH_SOUTH", machine_id="M2-B", start_s=2.0, end_s=5.0)[0])
        self.assertFalse(
            arb_latch.reserve_ordered_resources(resource_ids=["PINCH_SOUTH"], machine_id="M2-B", start_s=2.0, end_s=5.0)[0]
        )

        self.assertEqual(arb.detect_deadlock_cycle({"M2-A": "M2-B", "M2-B": "M2-A"}), ["M2-A", "M2-B"])
        self.assertEqual(arb.detect_deadlock_cycle({"M2-A": "M2-B"}), [])
        res_self = arb.resolve_deadlock(
            {"M2-A": "M2-A"},
            {"M2-A": pinch_coordination.MachineRuntimeState("M2-A", "M2", 4.0, 2.4, 0.0, "PINCH_NORTH")},
        )
        self.assertTrue(res_self["deadlock_detected"])
        self.assertIsNone(res_self["priority_machine"])
        res_south = arb.resolve_deadlock(
            {"M2-A": "M2-B", "M2-B": "M2-A"},
            {
                "M2-A": pinch_coordination.MachineRuntimeState("M2-A", "M2", 7.0, 2.175, 0.0, "PINCH_MID"),
                "M2-B": pinch_coordination.MachineRuntimeState("M2-B", "M2", 10.0, 2.4, 180.0, "PINCH_SOUTH"),
            },
        )
        self.assertEqual(res_south["yielding_machine"], "M2-B")
        self.assertEqual(res_south["yield_target_node"], "SOUTH_BAY")

        arb2 = pinch_coordination.LaneGraphArbiter()
        ok_edges, _, res_edges = arb2.reserve_ordered_resources(
            resource_ids=["E-05", "E-04", "PINCH_MID"], machine_id="M2-A", start_s=0.0, end_s=5.0
        )
        self.assertTrue(ok_edges)
        self.assertEqual([r.resource_id for r in res_edges], ["PINCH_MID", "E-04", "E-05"])
        # Single-occupancy mutual exclusion across PINCH_MID / E-04 / E-05
        arb_pinch = pinch_coordination.LaneGraphArbiter()
        self.assertTrue(arb_pinch.reserve_window(resource_id="E-04", machine_id="M2-A", start_s=0.0, end_s=5.0)[0])
        for conflicting_res in ("PINCH_MID", "E-04", "E-05"):
            ok_c, reason_c, _ = arb_pinch.reserve_window(
                resource_id=conflicting_res, machine_id="M2-B", start_s=2.0, end_s=6.0
            )
            self.assertFalse(ok_c, conflicting_res)
            self.assertIn("CONFLICT", reason_c)
            ok_ord_c, _, granted_c = arb_pinch.reserve_ordered_resources(
                resource_ids=["PINCH_SOUTH", conflicting_res], machine_id="M2-B", start_s=2.0, end_s=6.0
            )
            self.assertFalse(ok_ord_c, conflicting_res)
            self.assertEqual(granted_c, [])
        # grant_lease must detect active expired lease / clock rollback and latch dual-SF0 stop instead of overwriting
        arb_exp = pinch_coordination.LaneGraphArbiter()
        l1 = arb_exp.grant_lease("M2-A", 1.0, ttl_s=2.0)
        self.assertTrue(l1.active)
        l_late = arb_exp.grant_lease("M2-A", 3.5, ttl_s=2.0)
        self.assertFalse(l_late.active)
        self.assertTrue(arb_exp.dual_stop_latched)
        self.assertIn("LEASE_EXPIRED", arb_exp.dual_stop_reason)

        self.assertFalse(arb2.reserve_ordered_resources(resource_ids=[], machine_id="M2-A", start_s=0.0, end_s=5.0)[0])
        self.assertFalse(arb2.reserve_ordered_resources(resource_ids=["NO_SUCH_NODE"], machine_id="M2-A", start_s=0.0, end_s=5.0)[0])

    def test_pinch_entry_gate_blocks_any_missing_precondition(self) -> None:
        all_true = pinch_coordination.PinchRecoveryChecklist(
            dual_sf0_latched=True,
            opposing_machine_cleared=True,
            arm_secured=True,
            holding_brake_verified=True,
            loto_locked=True,
            prove_dead_verified=True,
            stored_energy_released=True,
        )
        ok, blockers = pinch_coordination.evaluate_pinch_entry_gate(all_true)
        self.assertTrue(ok)
        self.assertEqual(blockers, [])
        # Strict bool check: truthy non-bools (1, "yes") must be rejected
        for f in fields(all_true):
            for non_bool in (1, "yes"):
                ok_nb, blk_nb = pinch_coordination.evaluate_pinch_entry_gate(replace(all_true, **{f.name: non_bool}))  # type: ignore[arg-type]
                self.assertFalse(ok_nb, f"{f.name}={non_bool!r}")
                self.assertTrue(blk_nb)

        for f in fields(all_true):
            with self.subTest(missing=f.name):
                broken = replace(all_true, **{f.name: False})
                ok_b, blockers_b = pinch_coordination.evaluate_pinch_entry_gate(broken)
                self.assertFalse(ok_b)
                self.assertEqual(len(blockers_b), 1)

    def test_recovery_ladder_all_three_stages_and_all_five_t10_scenarios(self) -> None:
        r1 = pinch_coordination.run_recovery_ladder(remote_succeeds=True, manual_succeeds=False)
        r2 = pinch_coordination.run_recovery_ladder(remote_succeeds=False, manual_succeeds=True)
        r3 = pinch_coordination.run_recovery_ladder(remote_succeeds=False, manual_succeeds=False)
        self.assertEqual(r1["final_stage"], "REMOTE_RECOVERY")
        self.assertEqual(r2["final_stage"], "CONTROLLED_MANUAL_RECOVERY")
        self.assertEqual(r3["final_stage"], "TOW_EXTRACTION")
        self.assertEqual(r3["stages_attempted"], list(pinch_coordination.RECOVERY_STAGES))
        self.assertIsNone(r1["zero_energy_verified_before_tow"])
        self.assertIsNone(r2["zero_energy_verified_before_tow"])
        self.assertTrue(r3["zero_energy_verified_before_tow"])
        for rec in (r1, r2, r3):
            self.assertTrue(rec["within_10min_budget"])
            self.assertEqual(rec["unprotected_human_entries"], 0)
            self.assertEqual(rec["blocked_unsafe_entries"], 1)
        r_arm_fail = pinch_coordination.run_recovery_ladder(
            remote_succeeds=True, manual_succeeds=True, arm_stowed_remotely=False
        )
        self.assertEqual(r_arm_fail["final_stage"], "TOW_EXTRACTION")
        self.assertTrue(r_arm_fail["tow_performed"])
        self.assertTrue(r_arm_fail["zero_energy_verified_before_tow"])

        p3 = pinch_coordination.run_pillar3_analysis()
        self.assertEqual(p3["verdict"], "DOES NOT SERVE")
        self.assertEqual(p3["scenario_count"], 5)
        self.assertTrue(p3["all_scenarios_passed"])
        for sc in p3["scenarios"]:
            self.assertTrue(sc["pass"], sc["id"])
            for export_key in ("violations", "stop_events", "reservations", "lease_ids"):
                self.assertIn(export_key, sc, sc["id"])
            self.assertEqual(sc["violations"], [], sc["id"])
            inv = sc["invariants"]
            self.assertTrue(inv["pinch_mutual_exclusion_ok"], sc["id"])
            self.assertTrue(inv["zero_pinch_or_terminal_turns_ok"], sc["id"])
            self.assertTrue(inv["swept_wall_clearance_ok"], sc["id"])
            self.assertTrue(inv["swept_obb_collision_free_ok"], sc["id"])
            self.assertTrue(inv["speed_within_limit_ok"], sc["id"])
            self.assertTrue(inv["no_simultaneous_move_turn_ok"], sc["id"])
            self.assertTrue(inv["dual_stop_hold_ok"], sc["id"])
            self.assertTrue(inv["contact_within_5n"], sc["id"])
            self.assertGreater(inv["min_wall_clearance_mm"], 0.0, sc["id"])

            for frame in sc["frames"]:
                self.assertIn("min_wall_clearance_mm", frame)
                self.assertIn("sf0_latched_machines", frame)
                for m in frame["machines"]:
                    self.assertIn("lease_id", m)
                    if m["loto_zero_energy_verified"] and sc["id"] == "T10-S5" and frame is not sc["frames"][-1]:
                        self.assertFalse(m["holding_brake_engaged"])
                    elif m["sf0_latched"]:
                        self.assertTrue(m["holding_brake_engaged"], f"{sc['id']} t={frame['t_s']} {m['machine_id']}")
                        self.assertEqual(m["speed_mps"], 0.0)
                    elif abs(float(m["speed_mps"])) > 1e-9:
                        self.assertFalse(m["holding_brake_engaged"], f"{sc['id']} t={frame['t_s']} {m['machine_id']}")
                    else:
                        self.assertTrue(m["holding_brake_engaged"], f"{sc['id']} t={frame['t_s']} {m['machine_id']}")

    def test_swept_obb_verifier_catches_wall_clip_tunneling_and_pinch_turn(self) -> None:
        nodes, _ = pinch_coordination.build_t10_gallery_network()

        def make_frame(
            t_s: float,
            pa: tuple[float, float, float, str],
            pb: tuple[float, float, float, str],
            dual: bool = False,
            *,
            latched_a: bool | None = None,
            latched_b: bool | None = None,
        ) -> dict[str, object]:
            ma: dict[str, object] = {
                "machine_id": "M2-A", "x_m": pa[0], "y_m": pa[1], "heading_deg": pa[2], "node_id": pa[3], "speed_mps": 0.0
            }
            mb: dict[str, object] = {
                "machine_id": "M2-B", "x_m": pb[0], "y_m": pb[1], "heading_deg": pb[2], "node_id": pb[3], "speed_mps": 0.0
            }
            if latched_a is not None:
                ma["sf0_latched"] = latched_a
            if latched_b is not None:
                mb["sf0_latched"] = latched_b
            return {
                "t_s": t_s,
                "pinch_owner": None,
                "dual_stop_latched": dual,
                "separation_m": math.hypot(pa[0] - pb[0], pa[1] - pb[1]),
                "contact_force_n": 0.0,
                "event": "test",
                "machines": [ma, mb],
            }

        inv_empty = pinch_coordination._verify_trace_invariants([], nodes)
        self.assertEqual(inv_empty["violations"], ["EMPTY_TRACE"])
        for bool_k in (
            "speed_within_limit_ok", "swept_wall_clearance_ok", "swept_obb_collision_free_ok",
            "no_simultaneous_move_turn_ok", "dual_stop_hold_ok", "pinch_mutual_exclusion_ok",
            "zero_pinch_or_terminal_turns_ok", "contact_within_5n",
        ):
            self.assertFalse(inv_empty[bool_k], bool_k)

        inv_turn = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (7.0, 2.175, 0.0, "PINCH_MID"), (1.5, 4.6, 90.0, "REFUGE_BAY")),
                make_frame(2.0, (7.0, 2.175, 45.0, "PINCH_MID"), (1.5, 4.6, 90.0, "REFUGE_BAY")),
            ],
            nodes,
        )
        self.assertFalse(inv_turn["zero_pinch_or_terminal_turns_ok"])

        inv_tunnel = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (5.8, 2.175, 0.0, "PINCH_MID"), (8.2, 2.175, 180.0, "PINCH_MID")),
                make_frame(10.0, (8.2, 2.175, 0.0, "PINCH_MID"), (5.8, 2.175, 180.0, "PINCH_MID")),
            ],
            nodes,
        )
        self.assertFalse(inv_tunnel["swept_obb_collision_free_ok"])
        self.assertFalse(inv_tunnel["pinch_mutual_exclusion_ok"])

        inv_clip = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (7.0, 2.60, 0.0, "PINCH_MID"), (1.5, 4.6, 90.0, "REFUGE_BAY")),
            ],
            nodes,
        )
        self.assertFalse(inv_clip["swept_wall_clearance_ok"])

        inv_dual = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (4.0, 2.4, 0.0, "PINCH_NORTH"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True),
                make_frame(2.0, (4.5, 2.4, 0.0, "PINCH_NORTH"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True),
            ],
            nodes,
        )
        self.assertFalse(inv_dual["dual_stop_hold_ok"])
        inv_dual_rot = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (1.5, 2.4, 0.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True),
                make_frame(2.0, (1.5, 2.4, 45.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True),
            ],
            nodes,
        )
        self.assertFalse(inv_dual_rot["dual_stop_hold_ok"])
        self.assertIn("DUAL_STOP_MOTION_VIOLATION", inv_dual_rot["violations"])

        inv_nonmono = pinch_coordination._verify_trace_invariants(
            [
                make_frame(2.0, (1.5, 2.4, 0.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH")),
                make_frame(1.0, (1.5, 2.4, 0.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH")),
            ],
            nodes,
        )
        self.assertFalse(inv_nonmono["speed_within_limit_ok"])
        self.assertIn("NON_MONOTONIC_TIME", inv_nonmono["violations"])

        inv_tele = pinch_coordination._verify_trace_invariants(
            [
                make_frame(2.0, (1.5, 2.4, 0.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH")),
                make_frame(2.0, (2.0, 2.4, 0.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH")),
            ],
            nodes,
        )
        self.assertFalse(inv_tele["speed_within_limit_ok"])
        self.assertIn("ZERO_DT_TELEPORTATION", inv_tele["violations"])

        inv_partial_ok = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (4.0, 2.4, 0.0, "PINCH_NORTH"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True, latched_a=False, latched_b=True),
                make_frame(2.0, (3.2, 2.4, 0.0, "NORTH_BAY"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True, latched_a=False, latched_b=True),
            ],
            nodes,
        )
        self.assertTrue(inv_partial_ok["dual_stop_hold_ok"])
        inv_partial_fail = pinch_coordination._verify_trace_invariants(
            [
                make_frame(0.0, (4.0, 2.4, 0.0, "PINCH_NORTH"), (10.0, 2.4, 180.0, "PINCH_SOUTH"), dual=True, latched_a=False, latched_b=True),
                make_frame(2.0, (4.0, 2.4, 0.0, "PINCH_NORTH"), (9.5, 2.4, 180.0, "PINCH_SOUTH"), dual=True, latched_a=False, latched_b=True),
            ],
            nodes,
        )
        self.assertFalse(inv_partial_fail["dual_stop_hold_ok"])


class DeterminismOfflineHtmlAndIsolationTests(unittest.TestCase):
    def _cli_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC)
        return env

    def test_pythonhashseed_determinism_for_json_and_html(self) -> None:
        def run_with_seed(seed: str) -> tuple[bytes, bytes]:
            env = self._cli_env()
            env["PYTHONHASHSEED"] = seed
            json_out = subprocess.check_output(
                [sys.executable, "-m", "open_construction_equipment", "acms-engineering", "--json"],
                cwd=ROOT,
                env=env,
            )
            with tempfile.TemporaryDirectory() as tmp:
                html_path = Path(tmp) / "acms-engineering.html"
                subprocess.check_call(
                    [
                        sys.executable,
                        "-m",
                        "open_construction_equipment",
                        "acms-engineering",
                        "--out",
                        str(html_path),
                    ],
                    cwd=ROOT,
                    env=env,
                    stdout=subprocess.DEVNULL,
                )
                return json_out, html_path.read_bytes()

        json_0, html_0 = run_with_seed("0")
        json_42, html_42 = run_with_seed("42")
        self.assertEqual(json_0, json_42)
        self.assertEqual(html_0, html_42)

    def test_generated_offline_html_csp_spdx_ascii_links_and_json_roundtrip(self) -> None:
        html_path = ROOT / "docs/acms-engineering.html"
        self.assertTrue(html_path.is_file())
        content = html_path.read_text(encoding="utf-8")
        self.assertTrue(content.isascii())
        self.assertNotIn('href="../', content)
        self.assertNotIn('src="../', content)

        bundle = engineering_sim.build_engineering_bundle(ROOT)
        expected = engineering_sim.render_engineering_html(bundle)
        self.assertEqual(content, expected)
        rc = subprocess.call(
            [sys.executable, "-m", "open_construction_equipment", "acms-engineering", "--check"],
            cwd=ROOT,
            env=self._cli_env(),
            stdout=subprocess.DEVNULL,
        )
        self.assertEqual(rc, 0)

        self.assertTrue(content.startswith("<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->\n"))
        self.assertIn("AI-Assisted Concept-Only Offline Simulation", content)
        self.assertIn("<noscript><style>[role=\"tabpanel\"][hidden]", content)
        for panel_id in ("panel-p1", "panel-p2", "panel-p3"):
            self.assertIn(f'aria-controls="{panel_id}"', content)
        self.assertIn('id="slider-decel" type="range" min="1.0"', content)
        self.assertIn("@media print", content)

        csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', content)
        self.assertIsNotNone(csp)
        csp_val = csp.group(1)
        self.assertIn("default-src 'none'", csp_val)
        self.assertIn("img-src 'self' data:", csp_val)
        self.assertIn("base-uri 'none'", csp_val)
        self.assertIn("form-action 'none'", csp_val)
        expected_sha = base64.b64encode(
            hashlib.sha256(engineering_sim.SCRIPT_BODY.encode("utf-8")).digest()
        ).decode("ascii")
        self.assertIn(f"script-src 'sha256-{expected_sha}'", csp_val)
        script_src_part = next(p for p in csp_val.split(";") if "script-src" in p)
        self.assertNotIn("'unsafe-inline'", script_src_part)

        self.assertNotIn("https://", content)
        self.assertNotIn("http://", content.replace("http://www.w3.org/2000/svg", ""))
        for forbidden_net in ("fetch(", "XMLHttpRequest", "WebSocket", 'src="http', 'href="http'):
            self.assertNotIn(forbidden_net, content)

        m_json = re.search(
            r'<script type="application/json" id="oce-engineering-bundle">\n(.*?)\n</script>',
            content,
            re.S,
        )
        self.assertIsNotNone(m_json)
        parsed = json.loads(m_json.group(1))
        self.assertEqual(parsed["verdict"], "DOES NOT SERVE")
        self.assertEqual(parsed["gates_signed"], 0)
        self.assertFalse(parsed["bunker_habitable"])
        self.assertTrue(bundle["mpg01_summary"]["available"])
        self.assertEqual(bundle["mpg01_summary"]["missing_files"], [])
        self.assertTrue(bundle["catalog_summary"]["available"])
        self.assertEqual(bundle["catalog_summary"]["equipment_count"], 27)
        self.assertEqual(len(bundle["catalog_summary"]["acms_equipment"]), 5)

        # Missing & symlinked mpg01/catalog inputs degrade cleanly and record missing_files
        with tempfile.TemporaryDirectory() as tmp_miss:
            empty_root = Path(tmp_miss) / "empty"
            empty_root.mkdir()
            miss_mpg = engineering_sim._load_mpg01_summary(empty_root)
            self.assertFalse(miss_mpg["available"])
            self.assertEqual(len(miss_mpg["missing_files"]), 6)
            miss_cat = engineering_sim._load_catalog_summary(empty_root)
            self.assertFalse(miss_cat["available"])
            outside = Path(tmp_miss) / "outside.json"
            outside.write_text("{}\n", encoding="utf-8")
            (empty_root / "hardware/catalog").mkdir(parents=True)
            (empty_root / "hardware/catalog/equipment-database.json").symlink_to(outside)
            with self.assertRaisesRegex(OSError, "symlink"):
                engineering_sim._load_catalog_summary(empty_root)

        for href in re.findall(r'href="([^"]+)"', content):
            if href.startswith("#"):
                continue
            resolved = (html_path.parent / href.split("#")[0]).resolve()
            with self.subTest(href=href):
                self.assertTrue(resolved.is_relative_to((ROOT / "docs").resolve()))
                self.assertTrue(resolved.exists(), f"broken href in HTML: {href}")

    def test_adversarial_json_html_escaping_and_nan_rejection(self) -> None:
        for bad_payload in ({"x": float("nan")}, {"x": float("inf")}, {"x": -float("inf")}):
            with self.assertRaises(ValueError):
                engineering_sim._safe_inline_json(bad_payload)
            with self.assertRaises(ValueError):
                engineering_sim.bundle_to_json(bad_payload)

        bundle = copy.deepcopy(engineering_sim.build_engineering_bundle(ROOT))
        adversarial = '</script><!-- <b> & > "q"'
        bundle["pillar_2"]["t4_fault_injection_suite"]["scenarios"][0]["title"] = adversarial  # type: ignore[index]
        bundle["pillar_1"]["interface_coverage_audit"]["acms_if_030_audit"]["defects"][0] = adversarial  # type: ignore[index]
        rendered = engineering_sim.render_engineering_html(bundle, root=ROOT)

        m_json = re.search(
            r'<script type="application/json" id="oce-engineering-bundle">\n(.*?)\n</script>',
            rendered,
            re.S,
        )
        self.assertIsNotNone(m_json)
        raw_json = m_json.group(1)
        self.assertNotIn("</script", raw_json)
        self.assertNotIn("<!--", raw_json)
        self.assertIn("\\u003c", raw_json)
        self.assertIn("\\u003e", raw_json)
        self.assertIn("\\u0026", raw_json)
        roundtripped = json.loads(raw_json)
        self.assertEqual(
            roundtripped["pillar_2"]["t4_fault_injection_suite"]["scenarios"][0]["title"],
            adversarial,
        )
        self.assertIn("&lt;/script&gt;&lt;!-- &lt;b&gt; &amp; &gt; &quot;q&quot;", rendered)
        self.assertNotIn("<!-- <b>", rendered)

    @unittest.skipUnless(shutil.which("node"), "node executable required")
    def test_node_js_syntax_and_dom_harness(self) -> None:
        node = shutil.which("node")
        assert node is not None
        content = (ROOT / "docs/acms-engineering.html").read_text(encoding="utf-8")
        m_json = re.search(
            r'<script type="application/json" id="oce-engineering-bundle">\n(.*?)\n</script>',
            content,
            re.S,
        )
        m_js = re.search(r"<script>\n(.*?)\n</script>", content, re.S)
        self.assertIsNotNone(m_json)
        self.assertIsNotNone(m_js)
        js_code = m_js.group(1)

        with tempfile.TemporaryDirectory() as tmp:
            js_path = Path(tmp) / "viewer.js"
            js_path.write_text(js_code, encoding="utf-8")
            proc = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

            harness_path = Path(tmp) / "harness.js"
            bundle_json_path = Path(tmp) / "bundle.json"
            bundle_json_path.write_text(m_json.group(1), encoding="utf-8")
            harness_js = f"""
const fs = require('fs');
const bundleText = fs.readFileSync({json.dumps(str(bundle_json_path))}, 'utf8');
function makeNode(tag, id, initAttrs) {{
  const listeners = {{}};
  const attrs = Object.assign({{}}, initAttrs || {{}});
  return {{
    tagName: tag,
    id: id || '',
    disabled: false,
    value: id === 'slider-decel' ? '3.0' : (id === 'slider-grade' ? '15' : (id === 'slider-resp' ? '100' : (id === 'tbd-sweep-select' ? 'braking' : (id === 't4-scenario-select' ? 'T4-01' : (id === 't10-scenario-select' ? 'T10-S1' : '0'))))),
    max: '0',
    textContent: id === 'oce-engineering-bundle' ? bundleText : '',
    children: [],
    style: {{}},
    className: '',
    get firstChild() {{ return this.children[0] || null; }},
    appendChild(c) {{ this.children.push(c); return c; }},
    removeChild(c) {{ const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); }},
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    hasAttribute(k) {{ return Object.prototype.hasOwnProperty.call(attrs, k); }},
    addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    dispatch(ev, payload) {{ (listeners[ev] || []).forEach(fn => fn(payload || {{}})); }},
    focus() {{}},
    _attrs: attrs
  }};
}}
const ids = [
  'oce-engineering-bundle', 'oce-if-count',
  'tbd-sweep-select', 'tbd-sweep-svg', 'tbd-sweep-note',
  'slider-decel', 'slider-grade', 'slider-resp', 'out-decel', 'out-grade', 'out-resp',
  'stopping-readout', 'stopping-svg',
  't4-scenario-select', 't4-trace-detail',
  't10-scenario-select', 't10-frame-slider', 't10-frame-output',
  't10-prev', 't10-play', 't10-next', 't10-svg', 't10-hud'
];
const byId = Object.fromEntries(ids.map(id => [id, makeNode('div', id)]));
const tabs = [
  makeNode('button', 'tab-p1', {{ role: 'tab', 'aria-controls': 'panel-p1', 'aria-selected': 'true', tabindex: '0' }}),
  makeNode('button', 'tab-p2', {{ role: 'tab', 'aria-controls': 'panel-p2', 'aria-selected': 'false', tabindex: '-1' }}),
  makeNode('button', 'tab-p3', {{ role: 'tab', 'aria-controls': 'panel-p3', 'aria-selected': 'false', tabindex: '-1' }})
];
const panels = [
  makeNode('div', 'panel-p1', {{ role: 'tabpanel' }}),
  makeNode('div', 'panel-p2', {{ role: 'tabpanel', hidden: 'until-found' }}),
  makeNode('div', 'panel-p3', {{ role: 'tabpanel', hidden: 'until-found' }})
];
const ifBtns = [
  makeNode('button', '', {{ 'data-if-filter': 'all', 'aria-pressed': 'true' }}),
  makeNode('button', '', {{ 'data-if-filter': 'unmapped', 'aria-pressed': 'false' }}),
  makeNode('button', '', {{ 'data-if-filter': 'mapped', 'aria-pressed': 'false' }})
];
const ifRows = [
  makeNode('tr', '', {{ 'data-mapped': 'true' }}),
  makeNode('tr', '', {{ 'data-mapped': 'false' }})
];
let nextTimerId = 1;
const activeTimers = new Map();
let intervalCreates = 0;
global.setInterval = function(fn, _ms) {{
  const tid = nextTimerId++;
  activeTimers.set(tid, fn);
  intervalCreates += 1;
  return tid;
}};
global.clearInterval = function(tid) {{
  activeTimers.delete(tid);
}};
let reducedMotion = false;
const winListeners = {{}};
global.window = {{
  matchMedia(q) {{
    return {{ matches: reducedMotion && q.includes('prefers-reduced-motion') }};
  }},
  addEventListener(ev, fn) {{ (winListeners[ev] = winListeners[ev] || []).push(fn); }},
  dispatch(ev) {{ (winListeners[ev] || []).forEach(fn => fn({{}})); }}
}};
const docListeners = {{}};
global.document = {{
  readyState: 'complete',
  hidden: false,
  getElementById(id) {{ return byId[id] || null; }},
  querySelectorAll(sel) {{
    if (sel === '[role="tab"]') return tabs;
    if (sel === '[role="tabpanel"]') return panels;
    if (sel === '[data-if-filter]') return ifBtns;
    if (sel === '#oce-if-table tbody tr') return ifRows;
    return [];
  }},
  createElement(tag) {{ return makeNode(tag); }},
  createElementNS(_ns, tag) {{ return makeNode(tag); }},
  addEventListener(ev, fn) {{ (docListeners[ev] = docListeners[ev] || []).push(fn); }},
  dispatch(ev) {{ (docListeners[ev] || []).forEach(fn => fn({{}})); }}
}};
require({json.dumps(str(js_path))});

if (!byId['stopping-svg'].children.length) throw new Error('stopping-svg empty');
if (!byId['tbd-sweep-svg'].children.length) throw new Error('tbd-sweep-svg empty');
if (!byId['t10-svg'].children.length) throw new Error('t10-svg empty');
if (!byId['stopping-readout'].textContent.includes('1.78 m/s')) throw new Error('unexpected readout');
if (!byId['t10-hud'].textContent.includes('Frame 1/')) throw new Error('unexpected t10 hud');
if (!byId['t10-prev'].disabled) throw new Error('t10-prev should start disabled');
if (!byId['t10-frame-output'].textContent.startsWith('1/')) throw new Error('unexpected frame output');

if (!byId['oce-if-count'].textContent.includes('Showing 2 of 2')) throw new Error('initInterfaceFilter initial count');
ifBtns[2].dispatch('click');
if (ifRows[0].style.display !== '' || ifRows[1].style.display !== 'none') throw new Error('mapped filter failed');
if (!byId['oce-if-count'].textContent.includes('Showing 1 of 2')) throw new Error('mapped count failed');
ifBtns[1].dispatch('click');
if (ifRows[0].style.display !== 'none' || ifRows[1].style.display !== '') throw new Error('unmapped filter failed');
ifBtns[0].dispatch('click');

tabs[1].dispatch('click');
if (tabs[1].getAttribute('aria-selected') !== 'true' || panels[1].hasAttribute('hidden')) throw new Error('tab click failed');
tabs[1].dispatch('keydown', {{ key: 'ArrowRight', preventDefault() {{}} }});
if (tabs[2].getAttribute('aria-selected') !== 'true' || panels[2].hasAttribute('hidden')) throw new Error('tab ArrowRight failed');

function auditSvg(svgNode, label) {{
  const vb = svgNode.getAttribute('viewBox').split(' ').map(Number);
  const [vx, vy, vw, vh] = vb;
  const texts = svgNode.children.filter(c => c.tagName === 'text' && !c._attrs.transform);
  const boxes = texts.map(t => {{
    const fs = parseFloat(t._attrs['font-size'] || '10');
    const w = t.textContent.length * fs * 0.62;
    const h = fs * 1.05;
    const x = parseFloat(t._attrs.x);
    const y = parseFloat(t._attrs.y);
    const anchor = t._attrs['text-anchor'] || 'start';
    const x0 = anchor === 'middle' ? x - w / 2 : (anchor === 'end' ? x - w : x);
    return {{ text: t.textContent, x0, x1: x0 + w, y0: y - h * 0.85, y1: y + h * 0.15 }};
  }});
  for (const b of boxes) {{
    if (b.x0 < vx - 1 || b.x1 > vx + vw + 1 || b.y0 < vy - 1 || b.y1 > vy + vh + 1) {{
      throw new Error('SVG CLIP ' + label + ': ' + b.text);
    }}
  }}
  for (let i = 0; i < boxes.length; i++) {{
    for (let j = i + 1; j < boxes.length; j++) {{
      const a = boxes[i], b = boxes[j];
      if (Math.min(a.x1, b.x1) > Math.max(a.x0, b.x0) && Math.min(a.y1, b.y1) > Math.max(a.y0, b.y0)) {{
        throw new Error('SVG OVERLAP ' + label + ': ' + a.text + ' <-> ' + b.text);
      }}
    }}
  }}
}}
['braking', 'stability', 'stability-z085', 'hydraulic', 'thermal'].forEach(v => {{
  byId['tbd-sweep-select'].value = v;
  byId['tbd-sweep-select'].dispatch('change');
  auditSvg(byId['tbd-sweep-svg'], 'tbd-' + v);
}});
byId['tbd-sweep-select'].value = 'stability-z085';
byId['tbd-sweep-select'].dispatch('change');
if (!byId['tbd-sweep-svg'].children.some(c => c.tagName === 'text' && c.textContent === '1.97')) {{
  throw new Error('stability-z085 missing 1.97 failing bar');
}}

byId['slider-decel'].value = '1.2';
byId['slider-decel'].dispatch('input');
if (!byId['stopping-readout'].textContent.includes('RUNAWAY')) throw new Error('missing RUNAWAY readout');
auditSvg(byId['stopping-svg'], 'stop-runaway');
byId['slider-decel'].value = '3.0';
byId['slider-resp'].value = '120';
byId['slider-resp'].dispatch('input');
if (!byId['stopping-readout'].textContent.includes('RESPONSE > 100 ms LIMIT')) throw new Error('missing >100ms readout');
auditSvg(byId['stopping-svg'], 'stop-slow-resp');

['T4-01', 'T4-07', 'T4-08'].forEach(v => {{
  byId['t4-scenario-select'].value = v;
  byId['t4-scenario-select'].dispatch('change');
  const paras = byId['t4-trace-detail'].children.filter(c => c.tagName === 'p').map(c => c.textContent);
  if (!paras.some(t => t.includes('Mitigation:'))) throw new Error('missing Mitigation in ' + v);
}});

['T10-S1', 'T10-S2', 'T10-S3', 'T10-S4', 'T10-S5'].forEach(v => {{
  byId['t10-scenario-select'].value = v;
  byId['t10-scenario-select'].dispatch('change');
  auditSvg(byId['t10-svg'], v);
  byId['t10-next'].dispatch('click');
}});

byId['t10-scenario-select'].value = 'T10-S2';
byId['t10-scenario-select'].dispatch('change');
tabs[2].dispatch('click');
byId['t10-play'].dispatch('click');
if (activeTimers.size !== 1 || byId['t10-hud'].getAttribute('aria-live') !== 'off') {{
  throw new Error('timer failed to start or silence aria-live');
}}
for (let guard = 0; guard < 30 && activeTimers.size > 0; guard++) {{
  for (const fn of Array.from(activeTimers.values())) fn();
}}
if (activeTimers.size !== 0 || !byId['t10-next'].disabled || byId['t10-hud'].getAttribute('aria-live') !== 'polite') {{
  throw new Error('timer failed to stop cleanly at final frame');
}}

byId['t10-prev'].dispatch('click');
byId['t10-play'].dispatch('click');
if (activeTimers.size !== 1) throw new Error('timer did not start before tab switch');
tabs[0].dispatch('click');
if (activeTimers.size !== 0) throw new Error('tab switch did not stop replay timer');

tabs[2].dispatch('click');
byId['t10-play'].dispatch('click');
global.document.hidden = true;
global.document.dispatch('visibilitychange');
if (activeTimers.size !== 0) throw new Error('visibilitychange did not stop replay timer');

global.document.hidden = false;
byId['t10-play'].dispatch('click');
if (activeTimers.size !== 1) throw new Error('timer did not start before pagehide');
global.window.dispatch('pagehide');
if (activeTimers.size !== 0) throw new Error('pagehide did not stop replay timer');
const createsBefore = intervalCreates;
reducedMotion = true;
byId['t10-scenario-select'].value = 'T10-S1';
byId['t10-scenario-select'].dispatch('change');
byId['t10-play'].dispatch('click');
if (intervalCreates !== createsBefore || activeTimers.size !== 0) {{
  throw new Error('prefers-reduced-motion should not schedule interval');
}}
if (!byId['t10-frame-output'].textContent.startsWith('2/')) {{
  throw new Error('prefers-reduced-motion play should single-step to frame 2');
}}
byId['t10-frame-slider'].value = byId['t10-frame-slider'].max;
byId['t10-frame-slider'].dispatch('input');
byId['t10-play'].dispatch('click');
if (!byId['t10-frame-output'].textContent.startsWith('1/')) {{
  throw new Error('prefers-reduced-motion play at last frame should wrap to frame 1');
}}
console.log('NODE_DOM_HARNESS_OK');
"""
            harness_path.write_text(harness_js, encoding="utf-8")
            run_proc = subprocess.run([node, str(harness_path)], capture_output=True, text=True)
            self.assertEqual(run_proc.returncode, 0, run_proc.stderr)
            self.assertIn("NODE_DOM_HARNESS_OK", run_proc.stdout)

    def test_cli_controlled_exit_codes_for_bad_root_dir_and_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adir = Path(tmp) / "adir"
            adir.mkdir()
            asym = Path(tmp) / "asym.html"
            asym.symlink_to(Path(tmp) / "target.html")
            for args in (
                ["--root", str(adir)],
                ["--out", str(adir)],
                ["--out", str(asym)],
                ["--check", "--out", str(Path(tmp) / "standalone.html")],
            ):
                proc = subprocess.run(
                    [sys.executable, "-m", "open_construction_equipment", "acms-engineering", *args],
                    cwd=ROOT,
                    env=self._cli_env(),
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 2, f"{args}: {proc.stderr}")
                self.assertNotIn("Traceback", proc.stderr)

    def test_cli_lifecycle_and_out_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            env = self._cli_env()
            base_cmd = [sys.executable, "-m", "open_construction_equipment", "acms-engineering"]

            # 1. --json summary from foreign cwd
            summary = subprocess.run(
                [*base_cmd, "--json"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(summary.returncode, 0, summary.stderr)
            payload = json.loads(summary.stdout)
            self.assertEqual(payload["verdict"], "DOES NOT SERVE")
            self.assertEqual(payload["gates_signed"], 0)

            # 2. --out writes pure ASCII deterministic HTML outside docs/
            out = tmp_dir / "nested" / "sim.html"
            write = subprocess.run(
                [*base_cmd, "--out", str(out)],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(write.returncode, 0, write.stderr)
            self.assertTrue(out.is_file())
            written_html = out.read_text(encoding="utf-8")
            self.assertTrue(written_html.isascii())
            for href in re.findall(r'href="([^"]+)"', written_html):
                if href.startswith("#"):
                    continue
                self.assertNotIn("..", href, f"host-path traversal leak in --out HTML: {href}")
                self.assertTrue((ROOT / "docs" / href).resolve().is_file(), href)

            # 3. Scoped root --check catches missing and drifted output with exit 1 without mutating
            scoped = tmp_dir / "scoped_root"
            shutil.copytree(ROOT / "projects/acms01", scoped / "projects/acms01")
            shutil.copytree(ROOT / "projects/bunker01", scoped / "projects/bunker01")
            shutil.copytree(ROOT / "LICENSES", scoped / "LICENSES")
            for rel in (
                "LICENSE",
                "NOTICE.md",
                "hardware/ctl01/design-inputs.json",
                "hardware/ctl01/interface-control.md",
                "docs/decisions/ADR-0001-electric-compact-track-loader.md",
                "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
                "docs/validation-and-release.md",
                "docs/system-architecture.md",
                "docs/fabrication-economics.md",
                "docs/autonomy.md",
                "docs/terminology.md",
                "docs/engineering-status.md",
                "docs/repository-validation.md",
                "docs/references.md",
                "docs/index.html",
                "docs/acms-workcell.html",
                "docs/acms-service-bay.md",
                "docs/acms-room-assembly.md",
                "docs/acms-oce-engineering.md",
                "docs/room-assembly-preview.jpg",
                "docs/service-bay-preview.jpg",
            ):
                dst = scoped / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, dst)

            miss = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(miss.returncode, 1, miss.stderr)
            self.assertFalse((scoped / "docs/acms-engineering.html").exists())

            (scoped / "docs").mkdir(parents=True, exist_ok=True)
            (scoped / "docs/acms-engineering.html").write_text("drifted\n", encoding="utf-8")
            drift = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(drift.returncode, 1, drift.stderr)
            self.assertEqual((scoped / "docs/acms-engineering.html").read_text(encoding="utf-8"), "drifted\n")

            # 4. Ancestor symlink & FIFO output rejected with exit 2
            real_dir = tmp_dir / "real_out_dir"
            real_dir.mkdir()
            sym_dir = tmp_dir / "sym_out_dir"
            sym_dir.symlink_to(real_dir)
            sym_anc = subprocess.run(
                [*base_cmd, "--out", str(sym_dir / "x.html")],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sym_anc.returncode, 2, sym_anc.stderr)
            self.assertNotIn("Traceback", sym_anc.stderr)

            if hasattr(os, "mkfifo"):
                fifo_path = tmp_dir / "out.fifo"
                os.mkfifo(fifo_path)
                fifo_proc = subprocess.run(
                    [*base_cmd, "--out", str(fifo_path)],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(fifo_proc.returncode, 2, fifo_proc.stderr)
                self.assertNotIn("Traceback", fifo_proc.stderr)

            # 5. --check rejects symlink / dangling symlink / directory docs/acms-engineering.html with exit 2
            eng_target = scoped / "docs/acms-engineering.html"
            real_html = tmp_dir / "real_eng.html"
            real_html.write_text("placeholder\n", encoding="utf-8")

            eng_target.unlink()
            eng_target.symlink_to(real_html)
            sym_chk = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sym_chk.returncode, 2, sym_chk.stderr)
            self.assertNotIn("Traceback", sym_chk.stderr)

            eng_target.unlink()
            eng_target.symlink_to(tmp_dir / "missing_eng_target.html")
            dangle_chk = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dangle_chk.returncode, 2, dangle_chk.stderr)
            self.assertNotIn("Traceback", dangle_chk.stderr)

            eng_target.unlink()
            eng_target.mkdir()
            dir_chk = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dir_chk.returncode, 2, dir_chk.stderr)
            self.assertNotIn("Traceback", dir_chk.stderr)

    def test_strict_isolation_from_uncommitted_study_modules(self) -> None:
        forbidden_imports = {
            "acms_workcell",
            "acms_workcell_coordination",
            "acms_workcell_geometry",
            "acms_room",
            "acms_workcell_studio",
        }
        new_modules = (
            ROOT / "src/open_construction_equipment/acms_alignment.py",
            ROOT / "src/open_construction_equipment/acms_safety_gate.py",
            ROOT / "src/open_construction_equipment/acms_pinch_coordination.py",
            ROOT / "src/open_construction_equipment/acms_engineering.py",
        )
        for path in new_modules:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        parts = set(alias.name.split("."))
                        self.assertFalse(parts & forbidden_imports, f"{path} imports {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    mod_parts = set((node.module or "").split("."))
                    alias_names = {alias.name for alias in node.names}
                    self.assertFalse((mod_parts | alias_names) & forbidden_imports, f"{path} imports from Study 1-2")

    def test_companion_markdown_report_hygiene(self) -> None:
        doc = ROOT / "docs/acms-oce-engineering.md"
        self.assertTrue(doc.is_file())
        text = doc.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->\n"))
        self.assertIn("DOES NOT SERVE", text)
        self.assertIn("acms-engineering.html", text)
        self.assertNotIn("https://github.com/dylanstechmann/open-construction-equipment/blob/", text)
        for number, line in enumerate(text.splitlines(), 1):
            self.assertEqual(line, line.rstrip(" \t"), f"trailing whitespace on line {number}")

    def test_grant_lease_checks_active_expiry_before_latched_return_and_preserves_tiny_ttl(self) -> None:
        arb = pinch_coordination.LaneGraphArbiter()
        machines = {
            "M2-A": pinch_coordination.MachineRuntimeState("M2-A", "M2", 1.5, 4.6, 0.0, "REFUGE_BAY"),
            "M2-B": pinch_coordination.MachineRuntimeState("M2-B", "M2", 12.5, 2.4, 180.0, "SOUTH_BAY"),
        }
        arb.trigger_simultaneous_stop(now_s=1.0, source_machine_id="M2-B", reason="FAULT", machines=machines)
        ok, _ = arb.release_dual_stop(now_s=2.0, machines=machines, reset_verified=True, release_machines=("M2-A",))
        self.assertTrue(ok)
        l_a = arb.grant_lease("M2-A", now_s=2.0, ttl_s=2.0)
        self.assertTrue(l_a.active)
        # At t=5.0, M2-A's lease has expired; calling grant_lease on latched M2-B must latch BOTH machines.
        l_b = arb.grant_lease("M2-B", now_s=5.0, ttl_s=2.0)
        self.assertFalse(l_b.active)
        self.assertEqual(arb.sf0_latched_machines, {"M2-A", "M2-B"})
        self.assertFalse(arb.leases["M2-A"].active)

        # Tiny TTL must never round expiry_s below now_s.
        arb_tiny = pinch_coordination.LaneGraphArbiter()
        tiny = arb_tiny.grant_lease("M2-A", now_s=1.00004, ttl_s=1e-6)
        self.assertFalse(tiny.is_expired(1.00004))
        self.assertGreater(tiny.expiry_s, 1.00004)

        # Sub-100us timestamps must never round expiry_s UPWARD past now_s + LEASE_TTL_S.
        arb_strict = pinch_coordination.LaneGraphArbiter()
        strict_lease = arb_strict.grant_lease("M2-A", now_s=0.00006, ttl_s=pinch_coordination.LEASE_TTL_S)
        self.assertLessEqual(strict_lease.expiry_s, 0.00006 + pinch_coordination.LEASE_TTL_S)
        self.assertTrue(strict_lease.is_expired(0.00006 + pinch_coordination.LEASE_TTL_S + 1e-9))

    def test_engineering_html_section13_threshold_mobile_sticky_and_pagehide(self) -> None:
        bundle = engineering_sim.build_engineering_bundle(ROOT)
        self.assertEqual(len(bundle["ctl01_tbd_sizing"]), 4)
        self.assertEqual(len(bundle["tier_a_hardware_packages"]), 5)
        html = engineering_sim.render_engineering_html(bundle, root=ROOT)
        self.assertIn("1.20 m/s T4 ceiling; 1.67 m/s CTL-01 manual target", html)
        self.assertNotIn("2.22 m/s manual target", html)
        self.assertIn("thead th:first-child, tbody th { position: static; white-space: normal; }", html)
        self.assertIn("container-type: normal;", html)
        self.assertIn("window.addEventListener('pagehide', stopTimer)", html)
        self.assertIn("6 of those rows", html)
        self.assertIn("DI-APR-DEFLECTION-EXCEEDED", html)
        self.assertIn("DI-ABT-BINGHAM-HOSE-EXCEEDED", html)
        self.assertIn("ENG-C02", html)
        self.assertNotIn("No gallery clash (R0 unreviewed)", html)
        self.assertNotIn("pill-ok\">None surfaced", html)

    def test_standalone_module_main_check_json_drift_emits_empty_stdout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            drifted = Path(tmp) / "drifted.html"
            drifted.write_text("<html>stale</html>\n", encoding="ascii")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "open_construction_equipment.acms_engineering",
                    "--check",
                    "--json",
                    "--out",
                    str(drifted),
                ],
                cwd=ROOT,
                env=self._cli_env(),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)
            self.assertEqual(proc.stdout, "")


if __name__ == "__main__":
    unittest.main()

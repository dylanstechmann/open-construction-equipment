// SPDX-License-Identifier: Apache-2.0
// Portable C++17 host unit tests for ACMS-V2 dual-layer SF0/SF1 force-impedance gate.
#include "safety_impedance_gate.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <limits>

namespace {

using oce::acms_v2::CycleDecision;
using oce::acms_v2::CycleInputs;
using oce::acms_v2::GateReason;
using oce::acms_v2::GateState;
using oce::acms_v2::ImpedanceLimits;
using oce::acms_v2::SafetyImpedanceGate;

int g_checks = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

bool has_reason(const CycleDecision& d, GateReason r) {
  return std::find(d.reasons.begin(), d.reasons.end(), r) != d.reasons.end();
}

CycleInputs valid_base(std::uint64_t seq) {
  CycleInputs in{};
  in.envelope.device_id = 42;
  in.envelope.map_epoch_id = 7;
  in.envelope.sequence = seq;
  in.envelope.lease_age_s = 0.25;
  in.envelope.signature_valid = true;
  in.envelope.calibration_fresh = true;
  in.envelope.machine_health_ok = true;
  in.sf0.surviving_brake_circuits = 3;
  return in;
}

}  // namespace

int main() {
  // 1. Invalid constructor limits rejected
  bool threw = false;
  try {
    ImpedanceLimits bad{};
    bad.max_force_n = -1.0;
    SafetyImpedanceGate g(42, 7, bad);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "negative max_force_n must throw");

  SafetyImpedanceGate gate(42, 7);

  // 2. Starts disabled with zero wrench and inhibited frame
  auto d = gate.step(valid_base(1));
  check(d.state == GateState::disabled, "starts disabled");
  check(d.frame.motion_inhibited, "disabled inhibits bus frame");

  // 3. Arming requires zero pose/vel error
  auto arm_nonzero = valid_base(2);
  arm_nonzero.arm_request = true;
  arm_nonzero.pose_error.v[0] = 0.01;
  d = gate.step(arm_nonzero);
  check(d.state == GateState::disabled && has_reason(d, GateReason::arm_requires_zero),
        "arm_requires_zero enforced");

  // 4. Clean arm with 2-of-3 surviving brake circuits (single-fault brake survival) returns GateReason::armed
  auto arm_ok = valid_base(3);
  arm_ok.arm_request = true;
  arm_ok.sf0.surviving_brake_circuits = 2;
  d = gate.step(arm_ok);
  check(d.state == GateState::armed && has_reason(d, GateReason::armed) && !d.dither_recovery,
        "arms cleanly with 2-of-3 brake circuits and emits GateReason::armed");
  check(!d.frame.motion_inhibited, "armed frame uninhibited");

  // 5. Impedance force law + 120 N norm clamp (including finite 1e160 where x*x would overflow without std::hypot)
  auto step_cmd = valid_base(4);
  step_cmd.pose_error.v[0] = 0.20;  // 1800 * 0.20 = 360 N -> clamped to 120 N
  step_cmd.pose_error.v[5] = 0.10;  // 28 * 0.10 = 2.8 Nm
  d = gate.step(step_cmd);
  check(d.state == GateState::armed, "remains armed on saturation");
  check(std::abs(d.wrench_cmd.v[0] - 120.0) < 1e-9, "force norm clamped strictly to 120 N");
  check(std::abs(d.wrench_cmd.v[5] - 2.8) < 1e-9, "yaw torque accurate");
  check(has_reason(d, GateReason::command_saturated), "command_saturated flagged");

  auto large_finite = valid_base(5);
  large_finite.pose_error.v[0] = 1e160;
  d = gate.step(large_finite);
  check(d.state == GateState::armed && std::abs(d.wrench_cmd.v[0] - 120.0) < 1e-9,
        "1e160 pose_error clamps to 120 N via std::hypot instead of zeroing");

  // 6. Dither recovery threshold (92..120 N) activates without faulting
  auto dither_in = valid_base(6);
  dither_in.measured_wrench.v[2] = 100.0;
  d = gate.step(dither_in);
  check(d.state == GateState::armed && d.dither_recovery &&
            has_reason(d, GateReason::dither_recovery_active),
        "dither recovery activates at 100 N");

  // 7. Overflowing finite pose_error (1e307 -> +Inf) latches fault and inhibits motion (never emits NaN)
  auto overflow_in = valid_base(7);
  overflow_in.pose_error.v[0] = 1e307;
  d = gate.step(overflow_in);
  check(d.state == GateState::fault && has_reason(d, GateReason::invalid_telemetry) &&
            d.frame.motion_inhibited && d.wrench_cmd.v[0] == 0.0,
        "1e307 overflow latches fault and never emits NaN");

  // 8. Unauthenticated CY-23 reset (bad signature) is rejected
  auto unauth_reset = valid_base(8);
  unauth_reset.reset_request = true;
  unauth_reset.envelope.signature_valid = false;
  d = gate.step(unauth_reset);
  check(d.state == GateState::fault && has_reason(d, GateReason::cy23_bad_signature),
        "unauthenticated reset rejected");

  // 9. Pause never downgrades latched fault
  auto pause_while_fault = valid_base(9);
  pause_while_fault.pause = true;
  d = gate.step(pause_while_fault);
  check(d.state == GateState::fault && has_reason(d, GateReason::cy23_bad_signature),
        "pause preserves latched fault");

  // 10. Reset requires zero error, transitions to disabled (never auto-arms)
  auto reset_bad = valid_base(10);
  reset_bad.reset_request = true;
  reset_bad.pose_error.v[1] = 0.005;
  d = gate.step(reset_bad);
  check(d.state == GateState::fault && has_reason(d, GateReason::reset_requires_zero),
        "reset_requires_zero enforced");

  auto reset_ok = valid_base(11);
  reset_ok.reset_request = true;
  d = gate.step(reset_ok);
  check(d.state == GateState::disabled && has_reason(d, GateReason::reset_complete),
        "reset transitions cleanly to disabled");

  // 11. Re-arm and verify CY-23 replay + SF0 brake redundancy loss (< 2 circuits) trip fault
  auto rearm = valid_base(12);
  rearm.arm_request = true;
  check(gate.step(rearm).state == GateState::armed, "re-arm succeeds");

  auto replay = valid_base(12);
  d = gate.step(replay);
  check(d.state == GateState::fault && has_reason(d, GateReason::cy23_sequence_replay),
        "sequence replay latches fault");

  auto reset_r = valid_base(13);
  reset_r.reset_request = true;
  check(gate.step(reset_r).state == GateState::disabled, "reset after replay ok");
  auto rearm_b = valid_base(14);
  rearm_b.arm_request = true;
  check(gate.step(rearm_b).state == GateState::armed, "rearm before brake fault ok");

  auto brk_fail = valid_base(15);
  brk_fail.sf0.surviving_brake_circuits = 1;
  d = gate.step(brk_fail);
  check(d.state == GateState::fault && has_reason(d, GateReason::sf0_brake_redundancy_lost),
        "1-of-3 brake circuits triggers SF0 fault");

  // 12. Reset, re-arm, verify measured force > 120 N trips fault
  auto reset2 = valid_base(16);
  reset2.reset_request = true;
  check(gate.step(reset2).state == GateState::disabled, "reset2 ok");
  auto rearm2 = valid_base(17);
  rearm2.arm_request = true;
  check(gate.step(rearm2).state == GateState::armed, "rearm2 ok");

  auto overforce = valid_base(18);
  overforce.measured_wrench.v[2] = 125.0;
  d = gate.step(overforce);
  check(d.state == GateState::fault && has_reason(d, GateReason::force_limit_exceeded),
        "measured force > 120 N latches fault");

  // 13. Reset, re-arm, verify NaN telemetry latches invalid_telemetry
  auto reset3 = valid_base(19);
  reset3.reset_request = true;
  check(gate.step(reset3).state == GateState::disabled, "reset3 ok");
  auto rearm3 = valid_base(20);
  rearm3.arm_request = true;
  check(gate.step(rearm3).state == GateState::armed, "rearm3 ok");

  auto nan_in = valid_base(21);
  nan_in.pose_error.v[0] = std::numeric_limits<double>::quiet_NaN();
  d = gate.step(nan_in);
  check(d.state == GateState::fault && has_reason(d, GateReason::invalid_telemetry),
        "NaN telemetry latches fault");

  // 14. Default-constructed CycleInputs fails closed on arm (zero circuits, invalid signature, LOTO unproven)
  auto reset4 = valid_base(22);
  reset4.reset_request = true;
  check(gate.step(reset4).state == GateState::disabled, "reset4 ok");
  CycleInputs default_in{};
  default_in.arm_request = true;
  default_in.sf0.loto_required = true;
  default_in.sf0.shutter_interlock_open = true;
  d = gate.step(default_in);
  check(d.state == GateState::fault && has_reason(d, GateReason::sf0_brake_redundancy_lost) &&
            has_reason(d, GateReason::sf0_loto_not_proven_dead) &&
            has_reason(d, GateReason::sf0_shutter_interlock_open) &&
            has_reason(d, GateReason::cy23_bad_signature),
        "default-constructed CycleInputs fails closed across SF0 and CY-23");

  std::cout << "ACMS-V2 C++17 safety_impedance_gate host tests passed (" << g_checks << " checks).\n";
  return 0;
}

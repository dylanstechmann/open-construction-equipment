// SPDX-License-Identifier: Apache-2.0
// Standalone C++17 host tests for OCE-MPG-01 InterlockGateV2 (SIMULATION-ONLY, non-safety-rated).
#include "interlock_gate_v2.hpp"

#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

namespace {

using oce::mpg01::Config;
using oce::mpg01::DriveArchitecture;
using oce::mpg01::FaultFlags;
using oce::mpg01::MoveKind;
using oce::mpg01::MoveRequest;
using oce::mpg01::State;
using oce::mpg01::VehicleEnvelope;
using oce::mpg01::v2::ConfigV2;
using oce::mpg01::v2::InterlockGateV2;
using oce::mpg01::v2::MoveEvaluationInputV2;
using oce::mpg01::v2::OilGrade;
using oce::mpg01::v2::Reason;

void expect(bool cond, const char* msg) {
  if (!cond) {
    throw std::runtime_error(msg);
  }
}

bool has_reason(const std::vector<Reason>& reasons, Reason target) {
  return std::find(reasons.begin(), reasons.end(), target) != reasons.end();
}

MoveEvaluationInputV2 nominal_lift_2l3b() {
  MoveEvaluationInputV2 in;
  // (0,0) empty; (0,1), (0,2), (1,0), (1,1), (1,2) occupied
  in.occupied = {false, true, true, true, true, true};
  in.move = MoveRequest{MoveKind::lift_down, 1, 0, 0, 0};
  in.oil_temp_c = 25.0;
  in.active_lift_bays = 0;
  in.active_hpu_power_w = 0.0;
  in.requested_move_hpu_power_w = 3750.0;
  in.scan_dt_ms = 10.0;
  return in;
}

MoveEvaluationInputV2 nominal_shuttle_2l3b() {
  MoveEvaluationInputV2 in = nominal_lift_2l3b();
  in.move = MoveRequest{MoveKind::shuttle_left, 0, 1, 0, 0};
  in.requested_move_hpu_power_w = 1200.0;
  return in;
}

void test_dual_channel_discordance() {
  InterlockGateV2 gate(Config{});
  expect(gate.arm(false).permitted, "arm should permit");

  // 10 ms mismatch -> 1oo2 trip without SENSOR_DISCORDANCE
  MoveEvaluationInputV2 in = nominal_lift_2l3b();
  in.faults.estop_active = true;
  in.channel_b_present = true;
  in.channel_b.estop_active = false;
  in.scan_dt_ms = 10.0;
  const auto d1 = gate.evaluate_move(in);
  expect(d1.state == State::fault_latched, "1oo2 estop must latch");
  expect(has_reason(d1.reasons, Reason::estop_tripped), "estop_tripped missing");
  expect(!has_reason(d1.reasons, Reason::sensor_discordance), "discordance must not fire at 10 ms");

  // Second 10 ms mismatch -> cumulative 20 ms -> SENSOR_DISCORDANCE appended
  const auto d2 = gate.evaluate_move(in);
  expect(has_reason(d2.reasons, Reason::sensor_discordance), "discordance must fire at 20 ms");

  // Reset refused while channels disagree
  const auto bad_rst = gate.reset(in.faults, false, true, in.channel_b, 0.0, false);
  expect(!bad_rst.permitted, "reset must fail while channel A/B disagree");
  expect(has_reason(bad_rst.reasons, Reason::sensor_discordance), "reset must report discordance");

  // Reset succeeds when both channels clear
  const auto ok_rst = gate.reset(FaultFlags{}, false, true, FaultFlags{}, 0.0, false);
  expect(ok_rst.permitted && ok_rst.state == State::disabled, "clean reset must succeed");
}

void test_skew_and_rear_bumper() {
  InterlockGateV2 gate(Config{});
  expect(gate.arm(false).permitted, "arm");

  MoveEvaluationInputV2 in = nominal_lift_2l3b();
  in.cylinder_skew_mm = 24.99;
  expect(gate.evaluate_move(in).permitted, "24.99 mm skew must permit");

  in.cylinder_skew_mm = 25.0;
  const auto d_skew = gate.evaluate_move(in);
  expect(d_skew.state == State::fault_latched, "25.0 mm skew must latch");
  expect(has_reason(d_skew.reasons, Reason::cylinder_skew_fault), "cylinder_skew_fault missing");

  // Reset refused while skew remains >= 25.0 mm
  const auto bad_rst = gate.reset(FaultFlags{}, false, false, FaultFlags{}, 25.0, false);
  expect(!bad_rst.permitted, "reset must refuse while skew >= 25 mm");
  expect(gate.reset(FaultFlags{}, false, false, FaultFlags{}, 0.0, false).permitted, "clear reset");
  expect(gate.arm(false).permitted, "re-arm");

  // Non-finite skew fails closed to LIMIT_SWITCH_FAULT
  in.cylinder_skew_mm = std::numeric_limits<double>::quiet_NaN();
  const auto d_nan = gate.evaluate_move(in);
  expect(d_nan.state == State::fault_latched && has_reason(d_nan.reasons, Reason::limit_switch_fault),
         "NaN skew must latch LIMIT_SWITCH_FAULT");
  expect(gate.reset(FaultFlags{}, false).permitted && gate.arm(false).permitted, "reset+arm");

  // Rear bumper impact latches
  MoveEvaluationInputV2 sh = nominal_shuttle_2l3b();
  sh.rear_bumper_contact = true;
  const auto d_rb = gate.evaluate_move(sh);
  expect(d_rb.state == State::fault_latched && has_reason(d_rb.reasons, Reason::rear_bumper_impact),
         "rear bumper contact must latch");
  expect(!gate.reset(FaultFlags{}, false, false, FaultFlags{}, 0.0, true).permitted,
         "reset refused while bumper pressed");
}

void test_cold_oil_and_fan_stall_derate() {
  // ISO VG 46 cold hysteresis: -4.46 C trip, -1.46 C resume
  InterlockGateV2 g46(Config{}, ConfigV2{OilGrade::iso_vg46});
  expect(g46.arm(false).permitted, "arm vg46");
  MoveEvaluationInputV2 in = nominal_lift_2l3b();
  in.oil_temp_c = -4.46;
  expect(g46.evaluate_move(in).permitted, "-4.46 C inclusive must permit");
  in.oil_temp_c = -4.47;
  const auto dc = g46.evaluate_move(in);
  expect(!dc.permitted && has_reason(dc.reasons, Reason::oil_cold_cavitation_inhibit), "below floor inhibits");
  in.oil_temp_c = -1.47;
  expect(!g46.evaluate_move(in).permitted, "still inhibited below resume");
  in.oil_temp_c = -1.46;
  expect(g46.evaluate_move(in).permitted, "resumes at -1.46 C");

  // HVLP VG 32 cold hysteresis: -16.45 C trip, -13.45 C resume
  InterlockGateV2 g32(Config{}, ConfigV2{OilGrade::hvlp_vg32});
  expect(g32.arm(false).permitted, "arm hvlp32");
  in.oil_temp_c = -20.0;
  expect(!g32.evaluate_move(in).permitted, "HVLP32 inhibits at -20 C");
  in.oil_temp_c = -13.45;
  expect(g32.evaluate_move(in).permitted, "HVLP32 resumes at -13.45 C");

  // Cooler fan hysteresis (55/50 C) + 2000 ms stall -> sticky 60/55 C derate
  MoveEvaluationInputV2 sh = nominal_shuttle_2l3b();
  sh.oil_temp_c = 56.0;
  sh.scan_dt_ms = 500.0;
  sh.cooler_fan_tach_ok = false;
  for (int i = 0; i < 4; ++i) {
    const auto d = g46.evaluate_move(sh);
    expect(d.cooler_fan_command, "fan must command ON at 56 C");
    if (i < 3) expect(!d.fan_stall_derate, "derate must not fire before 2000 ms");
  }
  expect(g46.fan_stall_derate(), "derate must activate at 2000 ms");
  in.oil_temp_c = 61.0;
  in.cooler_fan_tach_ok = true;
  const auto d_der = g46.evaluate_move(in);
  expect(!d_der.permitted &&
             has_reason(d_der.reasons, Reason::oil_overtemp_inhibit) &&
             has_reason(d_der.reasons, Reason::cooler_fan_stall_derate),
         "sticky derate must inhibit at 61 C");
  expect(g46.reset(FaultFlags{}, false).permitted, "reset clears derate");
  expect(!g46.fan_stall_derate(), "derate cleared after reset");
}

void test_quarantine_ev_dock_backup_and_chain_bypass() {
  InterlockGateV2 gate(Config{});
  expect(gate.arm(false).permitted, "arm");

  // Quarantine bay 2
  MoveEvaluationInputV2 q = nominal_lift_2l3b();
  q.occupied = {false, true, false, true, true, true};
  q.move = MoveRequest{MoveKind::lift_down, 1, 2, 0, 2};
  q.quarantined_bays = {2};
  const auto dq = gate.evaluate_move(q);
  expect(dq.state == State::inhibited && has_reason(dq.reasons, Reason::bay_quarantined),
         "quarantined bay must inhibit");

  // EV dock energized on (1, 0)
  MoveEvaluationInputV2 ev = nominal_lift_2l3b();
  ev.ev_dock_energized_cells = {{1, 0}};
  const auto dev = gate.evaluate_move(ev);
  expect(dev.state == State::inhibited && has_reason(dev.reasons, Reason::ev_dock_energized_block),
         "energized EV dock must inhibit");

  // Backup 5 kW UPS cap
  MoveEvaluationInputV2 bk = nominal_lift_2l3b();
  bk.on_backup_power = true;
  bk.backup_inverter_rating_w = 5000.0;
  bk.requested_move_hpu_power_w = 3750.0;
  expect(gate.evaluate_move(bk).permitted, "3.75 kW permitted on 5 kW UPS");
  bk.requested_move_hpu_power_w = 11360.0;
  const auto dbk = gate.evaluate_move(bk);
  expect(dbk.state == State::inhibited && has_reason(dbk.reasons, Reason::backup_power_cap_defer),
         "11.36 kW deferred on 5 kW UPS");

  // All-chain 4L x 2B bypasses oil/skew gates while latching slack chain
  Config cfg4;
  cfg4.levels = 4;
  cfg4.bays = 2;
  cfg4.horizontal_slide_levels = {0, 3};
  cfg4.drive_architecture = DriveArchitecture::chain_hoist;
  InterlockGateV2 g4(cfg4);
  expect(g4.arm(false).permitted, "arm 4L2B");
  MoveEvaluationInputV2 c4;
  c4.occupied = {false, true, true, true, true, true, true, true};
  c4.move = MoveRequest{MoveKind::lift_down, 1, 0, 0, 0};
  c4.oil_temp_c = -20.0;
  c4.cylinder_skew_mm = 40.0;
  c4.requested_move_hpu_power_w = 3750.0;
  expect(g4.evaluate_move(c4).permitted, "all-chain ignores hydraulic oil/skew");
  c4.faults.slack_chain_fault = true;
  const auto dsc = g4.evaluate_move(c4);
  expect(dsc.state == State::fault_latched && has_reason(dsc.reasons, Reason::slack_chain_fault),
         "all-chain still latches slack chain");
}

}  // namespace

int main() {
  test_dual_channel_discordance();
  test_skew_and_rear_bumper();
  test_cold_oil_and_fan_stall_derate();
  test_quarantine_ev_dock_backup_and_chain_bypass();
  std::cout << "OCE-MPG-01 C++17 InterlockGateV2 host tests passed (SIMULATION-ONLY, non-safety-rated).\n";
  return 0;
}

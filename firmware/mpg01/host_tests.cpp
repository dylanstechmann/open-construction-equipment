// SPDX-License-Identifier: Apache-2.0
// Portable C++17 host tests for OCE-MPG-01 non-safety-rated safety-interlock reference gate.
#include "interlock_gate.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>

namespace {

using namespace oce::mpg01;

void check(bool condition, const char* message) {
  if (!condition) {
    std::cerr << "FAIL: " << message << "\n";
    std::exit(1);
  }
}

bool has_reason(const Decision& d, Reason target) {
  return std::find(d.reasons.begin(), d.reasons.end(), target) != d.reasons.end();
}

void test_constructor_validation() {
  {
    Config bad;
    bad.levels = 1;
    bool threw = false;
    try { InterlockGate gate(bad); } catch (const std::invalid_argument&) { threw = true; }
    check(threw, "levels < 2 must throw");
  }
  {
    Config bad;
    bad.bays = 1;
    bool threw = false;
    try { InterlockGate gate(bad); } catch (const std::invalid_argument&) { threw = true; }
    check(threw, "bays < 2 must throw");
  }
  {
    Config bad;
    bad.horizontal_slide_levels.clear();
    bool threw = false;
    try { InterlockGate gate(bad); } catch (const std::invalid_argument&) { threw = true; }
    check(threw, "empty horizontal_slide_levels must throw");
  }
  {
    Config bad;
    bad.horizontal_slide_levels = {2};
    bool threw = false;
    try { InterlockGate gate(bad); } catch (const std::invalid_argument&) { threw = true; }
    check(threw, "out-of-range slide level must throw");
  }
  {
    Config bad;
    bad.oil_temp_resume_c = 65.0;
    bad.oil_temp_inhibit_c = 65.0;
    bool threw = false;
    try { InterlockGate gate(bad); } catch (const std::invalid_argument&) { threw = true; }
    check(threw, "oil_temp_resume_c >= oil_temp_inhibit_c must throw for hyd_2to1");
  }
  {
    Config bad;
    bad.max_vehicle_mass_kg = std::numeric_limits<double>::quiet_NaN();
    bool threw = false;
    try { InterlockGate gate(bad); } catch (const std::invalid_argument&) { threw = true; }
    check(threw, "NaN physical limit must throw");
  }
}

void test_canonical_defaults_and_envelope() {
  InterlockGate gate(Config{});
  check(gate.config().max_vehicle_mass_kg == 2200.0, "default max mass 2200 kg");
  check(gate.config().max_vehicle_length_m == 4.90, "default max length 4.90 m");
  check(gate.config().max_vehicle_width_m == 2.05, "default max width 2.05 m");
  check(gate.config().max_vehicle_height_m == 1.85, "default max height 1.85 m");
  check(gate.config().oil_temp_inhibit_c == 65.0, "default oil inhibit 65.0 C");
  check(gate.config().oil_temp_resume_c == 60.0, "default oil resume 60.0 C");

  check(gate.arm(false).permitted, "clean arm succeeds");
  const auto ok = gate.check_vehicle_envelope({2200.0, 4.90, 2.05, 1.85});
  check(ok.permitted && ok.state == State::armed && has_reason(ok, Reason::ok),
        "exact envelope ceiling permitted");

  const double nan_v = std::numeric_limits<double>::quiet_NaN();
  const double inf_v = std::numeric_limits<double>::infinity();
  const std::vector<VehicleEnvelope> rejected = {
      {2200.1, 4.5, 1.9, 1.6},
      {1800.0, 4.91, 1.9, 1.6},
      {1800.0, 4.5, 2.06, 1.6},
      {1800.0, 4.5, 1.9, 1.86},
      {0.0, 4.5, 1.9, 1.6},
      {-100.0, 4.5, 1.9, 1.6},
      {nan_v, 4.5, 1.9, 1.6},
      {1800.0, inf_v, 1.9, 1.6},
  };
  for (const auto& veh : rejected) {
    const auto d = gate.check_vehicle_envelope(veh);
    check(!d.permitted && d.state == State::inhibited &&
              d.reasons.size() == 1 && d.reasons[0] == Reason::vehicle_over_envelope,
          "invalid/over-envelope vehicle must fail closed");
    check(gate.state() == State::armed, "envelope reject does not mutate supervisor state");
  }
}

void test_arm_fault_latch_zero_auto_restart_and_reset() {
  InterlockGate gate(Config{});
  const std::vector<bool> g0 = {false, true, true, true, true, true};

  MoveEvaluationInput shuttle{};
  shuttle.occupied = g0;
  shuttle.move = {MoveKind::shuttle_left, 0, 1, 0, 0};

  // Disabled gate refuses motion
  auto d = gate.evaluate_move(shuttle);
  check(!d.permitted && d.state == State::disabled && has_reason(d, Reason::disabled),
        "disabled gate refuses move");

  // Cannot arm with active motion command
  d = gate.arm(true);
  check(!d.permitted && d.state == State::disabled && has_reason(d, Reason::arm_requires_zero),
        "arm requires zero command");

  // Clean arm permits valid move
  d = gate.arm(false);
  check(d.permitted && d.state == State::armed && has_reason(d, Reason::armed), "clean arm");
  d = gate.evaluate_move(shuttle);
  check(d.permitted && d.state == State::armed && has_reason(d, Reason::ok), "valid shuttle permitted");

  // Hydraulic pressure drop latches FAULT_LATCHED with 0.015 m arrest drop
  MoveEvaluationInput hyd_drop = shuttle;
  hyd_drop.move = {MoveKind::lift_down, 1, 0, 0, 0};
  hyd_drop.faults.hydraulic_pressure_drop = true;
  d = gate.evaluate_move(hyd_drop);
  check(!d.permitted && d.state == State::fault_latched &&
            has_reason(d, Reason::hydraulic_pressure_drop) &&
            std::fabs(d.required_arrest_drop_m - 0.015) < 1e-9,
        "hydraulic pressure drop latches with arrest drop");

  // Clearing fault inputs never auto-restarts
  d = gate.evaluate_move(shuttle);
  check(!d.permitted && d.state == State::fault_latched &&
            has_reason(d, Reason::hydraulic_pressure_drop),
        "zero auto-restart when inputs clear");

  // Second fault preserves first cause
  MoveEvaluationInput second = shuttle;
  second.faults.slack_chain_fault = true;
  d = gate.evaluate_move(second);
  check(!d.permitted && d.state == State::fault_latched &&
            d.reasons.size() == 2 &&
            d.reasons[0] == Reason::hydraulic_pressure_drop &&
            d.reasons[1] == Reason::slack_chain_fault,
        "multi-fault latch preserves original cause");

  // Arm rejected while fault latched
  d = gate.arm(false);
  check(!d.permitted && d.state == State::fault_latched, "arm blocked while fault latched");

  // Reset blocked while cause active
  FaultFlags still_active{};
  still_active.estop_active = true;
  d = gate.reset(still_active, false);
  check(!d.permitted && d.state == State::fault_latched &&
            has_reason(d, Reason::estop_tripped) && has_reason(d, Reason::reset_cause_active),
        "reset blocked while fault active");

  // Reset blocked with non-zero command
  d = gate.reset(FaultFlags{}, true);
  check(!d.permitted && d.state == State::fault_latched &&
            has_reason(d, Reason::reset_requires_zero) &&
            has_reason(d, Reason::hydraulic_pressure_drop),
        "reset requires zero command and preserves latched causes");

  // Clean zero-command reset transitions to DISABLED (not ARMED)
  d = gate.reset(FaultFlags{}, false);
  check(d.permitted && d.state == State::disabled && has_reason(d, Reason::reset_complete),
        "clean reset returns to disabled");

  d = gate.evaluate_move(shuttle);
  check(!d.permitted && d.state == State::disabled, "still requires explicit arm after reset");
}

void test_thermal_hysteresis_hpu_cap_and_mutual_exclusion() {
  InterlockGate gate(Config{});
  check(gate.arm(false).permitted, "arm");
  const std::vector<bool> g0 = {false, true, true, true, true, true};

  MoveEvaluationInput lift{};
  lift.occupied = g0;
  lift.move = {MoveKind::lift_down, 1, 0, 0, 0};
  lift.oil_temp_c = 64.9;
  lift.requested_move_hpu_power_w = 5000.0;
  check(gate.evaluate_move(lift).permitted, "64.9 C permitted");

  // Cross 65.0 C inhibit ceiling
  lift.oil_temp_c = 65.0;
  auto d = gate.evaluate_move(lift);
  check(!d.permitted && d.state == State::inhibited && has_reason(d, Reason::oil_overtemp_inhibit),
        "65.0 C triggers thermal inhibit");
  check(gate.oil_inhibit_active(), "oil inhibit latched");

  // Horizontal electric shuttle remains allowed while oil cools
  MoveEvaluationInput shuttle{};
  shuttle.occupied = g0;
  shuttle.move = {MoveKind::shuttle_left, 0, 1, 0, 0};
  shuttle.oil_temp_c = 62.0;
  check(gate.evaluate_move(shuttle).permitted, "horizontal shuttle allowed during oil cool");

  // Vertical lift stays inhibited at 60.1 C, resumes at 60.0 C
  lift.oil_temp_c = 60.1;
  d = gate.evaluate_move(lift);
  check(!d.permitted && has_reason(d, Reason::oil_overtemp_inhibit), "hysteresis holds above 60 C");

  lift.oil_temp_c = 60.0;
  d = gate.evaluate_move(lift);
  check(d.permitted && d.state == State::armed && !gate.oil_inhibit_active(), "resumes at 60.0 C");

  // HPU concurrent lift bay cap & INT_MAX overflow safety check
  lift.active_lift_bays = 1;
  d = gate.evaluate_move(lift);
  check(!d.permitted && d.state == State::inhibited && has_reason(d, Reason::hpu_power_cap_defer),
        "concurrent lift bay cap defers move");

  lift.active_lift_bays = std::numeric_limits<int>::max();
  d = gate.evaluate_move(lift);
  check(!d.permitted && d.state == State::inhibited && has_reason(d, Reason::hpu_power_cap_defer),
        "INT_MAX active_lift_bays must defer cleanly without signed overflow UB");

  lift.active_lift_bays = 0;
  lift.active_hpu_power_w = 6000.0;
  lift.requested_move_hpu_power_w = 4001.0;
  d = gate.evaluate_move(lift);
  check(!d.permitted && d.state == State::inhibited && has_reason(d, Reason::hpu_power_cap_defer),
        "HPU power cap defers move");

  // Non-finite telemetry fails closed with LIMIT_SWITCH_FAULT
  lift.active_hpu_power_w = 0.0;
  lift.requested_move_hpu_power_w = 1000.0;
  lift.oil_temp_c = std::numeric_limits<double>::quiet_NaN();
  d = gate.evaluate_move(lift);
  check(!d.permitted && d.state == State::fault_latched && has_reason(d, Reason::limit_switch_fault),
        "NaN oil temp fails closed");

  // Active vertical bay blocks shuttle crossing that bay
  check(gate.reset(FaultFlags{}, false).permitted, "reset");
  check(gate.arm(false).permitted, "re-arm");
  shuttle.active_vertical_bays = {0};
  d = gate.evaluate_move(shuttle);
  check(!d.permitted && d.state == State::fault_latched && has_reason(d, Reason::mutual_exclusion_block),
        "active vertical bay blocks shuttle");
}

void test_chain_hoist_4l2b() {
  Config cfg{};
  cfg.levels = 4;
  cfg.bays = 2;
  cfg.horizontal_slide_levels = {0, 2};
  cfg.drive_architecture = DriveArchitecture::chain_hoist;
  InterlockGate gate(cfg);
  check(gate.arm(false).permitted, "arm 4L2B");

  const std::vector<bool> g4 = {
      false, true,
      true, true,
      true, true,
      true, true,
  };
  MoveEvaluationInput lift{};
  lift.occupied = g4;
  lift.move = {MoveKind::lift_down, 1, 0, 0, 0};
  lift.oil_temp_c = 95.0;
  lift.active_lift_bays = 2;
  lift.active_hpu_power_w = 20000.0;
  lift.requested_move_hpu_power_w = 15000.0;
  check(gate.evaluate_move(lift).permitted, "chain_hoist bypasses hydraulic thermal/HPU inhibit");
}

}  // namespace

int main() {
  test_constructor_validation();
  test_canonical_defaults_and_envelope();
  test_arm_fault_latch_zero_auto_restart_and_reset();
  test_thermal_hysteresis_hpu_cap_and_mutual_exclusion();
  test_chain_hoist_4l2b();
  std::cout << "OCE-MPG-01 C++17 safety-interlock host tests passed (SIMULATION-ONLY, non-safety-rated).\n";
  return 0;
}

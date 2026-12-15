// SPDX-License-Identifier: Apache-2.0
// Portable C++17 host tests for ACMS-V2 Rig 3 M-SET truss & dual-tracker placement sequencer.
#include "rig3_truss_placement.hpp"

#include <cmath>
#include <iostream>

using namespace oce::acms_v2;

namespace {

int checks_passed = 0;

void expect(bool cond, const char* msg) {
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
  ++checks_passed;
}

Rig3Inputs safe_nominal_inputs() {
  Rig3Inputs in{};
  in.estop_released = true;
  in.light_curtain_clear = true;
  in.climbing_pawls_locked = true;
  in.trolley_at_home = true;
  in.head_retracted_clear = true;
  in.tracker_a_ok = true;
  in.tracker_b_ok = true;
  in.tracker_divergence_mm = 0.15;
  in.xy_error_mm = 18.0;
  in.z_error_mm = 12.0;
  in.ft_lateral_n = 40.0;
  in.pad_contact_stress_mpa = 0.075;
  in.hoist_load_kg = 150.15;
  in.wind_speed_mps = 4.5;
  return in;
}

}  // namespace

int main() {
  // 1. Config validation
  {
    bool threw = false;
    try {
      Rig3Config bad{};
      bad.max_ft_lateral_n = 0.0;
      Rig3PlacementController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "zero max_ft_lateral_n rejected");

    threw = false;
    try {
      Rig3Config bad{};
      bad.wind_resume_hysteresis_mps = 14.0;
      Rig3PlacementController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "wind resume >= operating rejected");

    threw = false;
    try {
      Rig3Config bad{};
      bad.unloaded_release_kg = 1200.0;
      Rig3PlacementController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "unloaded_release_kg >= max_hoist_load_kg rejected");

    threw = false;
    try {
      Rig3Config bad{};
      bad.seat_dwell_s = 35.0;
      Rig3PlacementController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "seat_dwell_s >= stage_timeout_s rejected");
  }

  // 2. Default unwired inputs fail closed immediately with brake & anti-drop engaged
  {
    Rig3PlacementController ctrl{};
    Rig3Inputs unwired{};
    auto out = ctrl.step(unwired, 0.05);
    expect(out.state == Rig3State::fault, "unwired inputs fault");
    expect(out.fault == Rig3Fault::estop, "unwired inputs hit estop first");
    expect(!out.trolley_drive_enable && !out.z_servo_enable, "unwired disables motion");
    expect(out.hoist_brake_engage, "unwired engages hoist brake");
    expect(out.anti_drop_latch_cmd && !out.latch_release_cmd, "unwired retains anti-drop latch");
  }

  // 3. Full nominal cycle (unloaded homing -> tracker_lock -> pick -> transit -> apriltag -> seat -> release -> retract -> complete)
  {
    Rig3PlacementController ctrl{};
    auto in = safe_nominal_inputs();
    in.trolley_at_home = false;
    in.hoist_load_kg = 5.0;  // empty retracted head before homing
    in.head_retracted_clear = true;
    in.start_request = true;
    auto out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::homing, "starts in homing when unloaded & retracted");
    expect(out.trolley_drive_enable && !out.hoist_brake_engage, "homing enables drive & releases brake");

    in.trolley_at_home = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::tracker_lock, "arrives at tracker_lock");

    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::pick_verify, "transitions to pick_verify with dual tracker lock");
    expect(out.anti_drop_latch_cmd && !out.latch_release_cmd, "pick_verify keeps latch engaged");

    // Pick block (150.15 kg) without mechanical backup latch yet -> stays in pick_verify
    in.hoist_load_kg = 150.15;
    in.head_retracted_clear = false;
    in.core_backup_latch_engaged = false;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::pick_verify, "stays in pick_verify until backup latch engages");

    in.core_backup_latch_engaged = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::transit, "enters transit once latched and loaded");
    expect(out.trolley_drive_enable && out.z_servo_enable && !out.reduced_speed_mode, "nominal dual transit full speed");

    in.at_transit_target = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::apriltag_approach, "enters apriltag_approach");
    expect(out.reduced_speed_mode, "apriltag_approach uses reduced speed");

    in.apriltag_locked = true;
    in.xy_error_mm = 0.65;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::ft_impedance_seat, "enters ft_impedance_seat inside 1.0 mm");

    // Cannot release while load still on hoist (> 25 kg)
    in.block_contact_seated = true;
    in.xy_error_mm = 0.12;
    in.z_error_mm = 0.11;
    in.hoist_load_kg = 80.0;
    out = ctrl.step(in, 0.40);
    expect(out.state == Rig3State::ft_impedance_seat, "never releases while load still carried on hoist");

    // Load transfers to lower course (<= 25 kg) -> dwell 0.30 s
    in.hoist_load_kg = 10.0;
    out = ctrl.step(in, 0.15);
    expect(out.state == Rig3State::ft_impedance_seat, "seat dwell enforces full 0.30 s");
    out = ctrl.step(in, 0.20);
    expect(out.state == Rig3State::latch_release, "enters latch_release after verified unloaded seat dwell");
    expect(out.latch_release_cmd && !out.anti_drop_latch_cmd, "issues latch_release_cmd only after seated unload");
    expect(out.hoist_brake_engage, "brake engaged during latch_release");

    in.gripper_released = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::retract, "enters retract after release");
    expect(!out.trolley_drive_enable && out.z_servo_enable, "retract lifts Z only");

    in.head_retracted_clear = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::complete && out.trial_record_ready, "reaches complete and marks record ready");
    expect(out.hoist_brake_engage && !out.z_servo_enable, "complete engages brake");

    in.start_request = false;
    in.reset_request = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::idle, "resets cleanly from complete to idle");
  }

  // 4. Round 1 C5 regressions: fault reset retains anti-drop latch when loaded; wind_hold resume re-validates optical/latch on same tick; start in high wind holds; retract blocks snagged load; pick_verify checks dual-tracker loss
  {
    // 4a. Fault reset with 150 kg still suspended NEVER drops anti_drop_latch_cmd
    Rig3PlacementController ctrl{};
    auto in = safe_nominal_inputs();
    in.hoist_load_kg = 150.15;
    in.estop_released = false;
    ctrl.step(in, 0.05);
    in.estop_released = true;
    in.reset_request = true;
    auto out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::idle && out.anti_drop_latch_cmd && !out.latch_release_cmd,
           "fault reset with 150 kg suspended retains anti_drop_latch_cmd in idle");

    // 4b. Starting in > 12 m/s wind enters wind_hold directly without 1-tick drive enable
    in.reset_request = false;
    in.trolley_at_home = false;
    in.hoist_load_kg = 5.0;
    in.wind_speed_mps = 14.5;
    in.start_request = true;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::wind_hold && out.hoist_brake_engage && !out.trolley_drive_enable,
           "high wind at start enters wind_hold with zero 1-tick motion");

    // 4c. wind_hold resume re-checks dual-tracker loss on the SAME tick (no 1-tick bypass!)
    Rig3PlacementController ctrl2{};
    auto in2 = safe_nominal_inputs();
    in2.start_request = true;
    ctrl2.step(in2, 0.05);  // tracker_lock
    ctrl2.step(in2, 0.05);  // pick_verify
    in2.core_backup_latch_engaged = true;
    ctrl2.step(in2, 0.05);  // transit
    in2.wind_speed_mps = 13.5;
    out = ctrl2.step(in2, 0.05);
    expect(out.state == Rig3State::wind_hold, "enters wind_hold from transit");
    in2.wind_speed_mps = 9.0;
    in2.resume_request = true;
    in2.tracker_a_ok = false;
    in2.tracker_b_ok = false;
    out = ctrl2.step(in2, 0.05);
    expect(out.state == Rig3State::fault && out.fault == Rig3Fault::dual_tracker_loss,
           "wind_hold resume with dual tracker loss faults immediately without 1-tick drive");
    expect(!out.trolley_drive_enable && out.hoist_brake_engage && out.anti_drop_latch_cmd,
           "wind_hold resume fault engages brake & retains load");

    // 4d. Backup latch drop DURING wind_hold faults immediately
    Rig3PlacementController ctrl3{};
    auto in3 = safe_nominal_inputs();
    in3.start_request = true;
    ctrl3.step(in3, 0.05);  // tracker_lock
    ctrl3.step(in3, 0.05);  // pick_verify
    in3.core_backup_latch_engaged = true;
    ctrl3.step(in3, 0.05);  // transit
    in3.wind_speed_mps = 13.5;
    ctrl3.step(in3, 0.05);  // wind_hold
    in3.core_backup_latch_engaged = false;
    out = ctrl3.step(in3, 0.05);
    expect(out.state == Rig3State::fault && out.fault == Rig3Fault::gripper_latch_not_locked,
           "backup latch drop during wind_hold faults immediately");

    // 4e. Dual-tracker loss during pick_verify faults before entering transit
    Rig3PlacementController ctrl4{};
    auto in4 = safe_nominal_inputs();
    in4.start_request = true;
    ctrl4.step(in4, 0.05);  // tracker_lock
    ctrl4.step(in4, 0.05);  // pick_verify
    in4.core_backup_latch_engaged = true;
    in4.tracker_a_ok = false;
    in4.tracker_b_ok = false;
    out = ctrl4.step(in4, 0.05);
    expect(out.state == Rig3State::fault && out.fault == Rig3Fault::dual_tracker_loss,
           "dual-tracker loss in pick_verify blocks transit");

    // 4f. Snagged load (> 25 kg) during retract faults & re-asserts anti-drop latch
    Rig3PlacementController ctrl5{};
    auto in5 = safe_nominal_inputs();
    in5.start_request = true;
    ctrl5.step(in5, 0.05);  // tracker_lock
    ctrl5.step(in5, 0.05);  // pick_verify
    in5.core_backup_latch_engaged = true;
    ctrl5.step(in5, 0.05);  // transit
    in5.at_transit_target = true;
    ctrl5.step(in5, 0.05);  // apriltag
    in5.apriltag_locked = true;
    in5.xy_error_mm = 0.5;
    ctrl5.step(in5, 0.05);  // ft_seat
    in5.block_contact_seated = true;
    in5.xy_error_mm = 0.1;
    in5.z_error_mm = 0.1;
    in5.hoist_load_kg = 5.0;
    ctrl5.step(in5, 0.35);  // latch_release
    in5.gripper_released = true;
    in5.head_retracted_clear = false;
    ctrl5.step(in5, 0.05);  // retract
    in5.hoist_load_kg = 90.0;  // snagged block!
    out = ctrl5.step(in5, 0.05);
    expect(out.state == Rig3State::fault && out.fault == Rig3Fault::gripper_latch_not_locked && out.anti_drop_latch_cmd,
           "snagged load during retract faults and retains anti-drop latch");
  }

  // 5. Single-tracker occlusion continues safely; dual loss faults; divergence faults
  {
    Rig3PlacementController ctrl{};
    auto in = safe_nominal_inputs();
    in.start_request = true;
    ctrl.step(in, 0.05);  // tracker_lock
    ctrl.step(in, 0.05);  // pick_verify
    in.core_backup_latch_engaged = true;
    ctrl.step(in, 0.05);  // transit

    in.tracker_b_ok = false;
    auto out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::transit && out.degraded_single_tracker && out.reduced_speed_mode,
           "single-tracker occlusion continues in degraded reduced-speed mode");

    in.tracker_a_ok = false;
    out = ctrl.step(in, 0.05);
    expect(out.state == Rig3State::fault && out.fault == Rig3Fault::dual_tracker_loss, "dual tracker loss faults closed");
    expect(out.hoist_brake_engage && out.anti_drop_latch_cmd, "dual loss retains load & engages brake");
  }

  // 6. Dual-tracker divergence (> 1.5 mm) & wind hysteresis & severe wind
  {
    Rig3PlacementController ctrl{};
    auto in = safe_nominal_inputs();
    in.start_request = true;
    ctrl.step(in, 0.05);
    in.tracker_divergence_mm = 2.1;
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::tracker_divergence, "tracker divergence faults");

    Rig3PlacementController ctrlw{};
    auto inw = safe_nominal_inputs();
    inw.start_request = true;
    ctrlw.step(inw, 0.05);
    ctrlw.step(inw, 0.05);
    inw.core_backup_latch_engaged = true;
    ctrlw.step(inw, 0.05);
    inw.wind_speed_mps = 13.5;
    expect(ctrlw.step(inw, 0.05).state == Rig3State::wind_hold, "wind > 12 m/s holds");
    inw.wind_speed_mps = 11.0;
    inw.resume_request = true;
    expect(ctrlw.step(inw, 0.05).state == Rig3State::wind_hold, "hysteresis holds above 10 m/s");
    inw.wind_speed_mps = 9.5;
    expect(ctrlw.step(inw, 0.05).state == Rig3State::transit, "resumes transit <= 10 m/s");
    inw.wind_speed_mps = 22.0;
    expect(ctrlw.step(inw, 0.05).fault == Rig3Fault::wind_severe, "severe wind > 20 m/s faults");
  }

  // 7. Pad overstress, F/T overload, hoist overload, climbing pawl, light curtain, NaN, dt<=0, timeout
  {
    Rig3PlacementController ctrl{};
    auto in = safe_nominal_inputs();
    in.pad_contact_stress_mpa = 0.25;
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::pad_overstress, "pad overstress faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    in.ft_lateral_n = 260.0;
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::ft_overload, "F/T > 250 N faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    in.hoist_load_kg = 1100.0;
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::hoist_overload, "hoist > 1000 kg faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    in.climbing_pawls_locked = false;
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::climbing_pawl_open, "climbing pawl open faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    in.light_curtain_clear = false;
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::light_curtain_open, "light curtain break faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    in.xy_error_mm = std::nan("");
    expect(ctrl.step(in, 0.05).fault == Rig3Fault::invalid_telemetry, "NaN telemetry faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    expect(ctrl.step(in, 0.0).fault == Rig3Fault::invalid_telemetry, "dt <= 0 faults");

    in = safe_nominal_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.05);
    in.reset_request = false;
    in.trolley_at_home = false;
    in.hoist_load_kg = 5.0;
    in.head_retracted_clear = true;
    in.start_request = true;
    ctrl.step(in, 0.05);  // homing
    expect(ctrl.step(in, 31.0).fault == Rig3Fault::stage_timeout, "homing timeout faults");
  }

  std::cout << "PASS: acms_v2_rig3_truss_placement_tests (" << checks_passed << " checks)\n";
  return 0;
}

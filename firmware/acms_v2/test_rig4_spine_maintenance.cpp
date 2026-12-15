// SPDX-License-Identifier: Apache-2.0
// Portable C++17 host tests for ACMS-V2 Rig 4 M-SERVE + 2.70x1.50 m spine mock-bay sequencer.
#include "rig4_spine_maintenance.hpp"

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

Rig4Inputs safe_nav_inputs() {
  Rig4Inputs in{};
  in.estop_released = true;
  in.aisle_bumpers_clear = true;
  in.outriggers_stowed = true;
  in.outriggers_deployed = false;
  in.wheel_speed_mps = 0.0;
  in.cartridge_mass_kg = 250.0;
  in.carriage_extension_m = 0.0;
  in.outrigger_left_load_n = 0.0;
  in.outrigger_right_load_n = 0.0;
  in.residual_bus_v = 0.15;
  in.cam_force_n = 65.0;
  in.sscb_trip_us = 36.0;
  in.insulation_mohm = 420.0;
  in.pe_resistance_ohm = 0.04;
  in.proof_drop_kpa = 0.35;
  in.jetter_pressure_mpa = 0.0;
  in.drain_flow_restored_pct = 100.0;
  return in;
}

}  // namespace

int main() {
  // 1. Config validation
  {
    bool threw = false;
    try {
      Rig4Config bad{};
      bad.max_jetter_pressure_mpa = 0.0;
      Rig4SpineController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "zero max_jetter_pressure_mpa rejected");

    threw = false;
    try {
      Rig4Config bad{};
      bad.heavy_cartridge_threshold_kg = 300.0;
      Rig4SpineController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "heavy_cartridge_threshold >= max_cartridge_mass rejected");

    threw = false;
    try {
      Rig4Config bad{};
      bad.outrigger_clear_threshold_n = 350.0;
      Rig4SpineController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "outrigger_clear_threshold >= min_outrigger_preload rejected");

    threw = false;
    try {
      Rig4Config bad{};
      bad.min_drain_flow_pct = 105.0;
      Rig4SpineController ctrl(bad);
      (void)ctrl;
    } catch (const std::invalid_argument&) {
      threw = true;
    }
    expect(threw, "min_drain_flow_pct > 100 rejected");
  }

  // 2. Unwired inputs fail closed with SSCB open and brakes engaged
  {
    Rig4SpineController ctrl{};
    Rig4Inputs unwired{};
    auto out = ctrl.step(unwired, 0.1);
    expect(out.state == Rig4State::fault && out.fault == Rig4Fault::estop, "unwired hits estop");
    expect(!out.wheel_drive_enable && out.wheel_brake_engage, "unwired brakes wheels");
    expect(out.bay_sscb_open_cmd && !out.bay_sscb_close_cmd, "unwired forces SSCB open");
    expect(!out.carriage_extend_enable && !out.jetter_pump_enable, "unwired disables all actuators");
  }

  // 3. Complete 250 kg cartridge swap + prove-dead + SSCB/hydronic commissioning + shutter-before-SSCB-close
  {
    Rig4SpineController ctrl{};
    auto in = safe_nav_inputs();
    in.start_request = true;
    auto out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::nav_approach && out.wheel_drive_enable && !out.wheel_brake_engage, "enters nav_approach");

    in.arrived_at_bay = true;
    in.wheel_speed_mps = 0.0;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::outrigger_deploy_preload && out.outrigger_deploy_cmd, "enters outrigger_deploy_preload");
    expect(!out.wheel_drive_enable && out.wheel_brake_engage, "brakes wheels before outrigger deploy");

    in.outriggers_stowed = false;
    in.outriggers_deployed = true;
    in.outrigger_left_load_n = 900.0;
    in.outrigger_right_load_n = 900.0;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::prove_dead_loto && out.bay_sscb_open_cmd && !out.bay_sscb_close_cmd, "enters prove_dead_loto");

    in.bay_sscb_open_verified = true;
    in.residual_bus_v = 48.0;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::prove_dead_loto && !out.shutter_open_cmd, "live bus blocks shutter_open");

    in.residual_bus_v = 0.15;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::shutter_open && out.shutter_open_cmd, "opens shutter once <= 1.0 V");

    in.shutter_open_confirmed = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::manifold_unlock && out.manifold_cam_enable, "unlocks 6S manifold");

    in.manifold_unlocked = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::cartridge_extract_insert && out.carriage_extend_enable, "enables heavy carriage swap");

    in.carriage_extension_m = 0.55;
    in.cartridge_swap_complete = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::manifold_lock && out.manifold_cam_enable, "locks 6S manifold after swap");

    in.carriage_extension_m = 0.0;
    in.manifold_locked = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::post_swap_commission && !out.bay_sscb_close_cmd, "SSCB stays open until commissioning passes");

    in.commission_measurements_ready = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::shutter_close && out.shutter_close_cmd, "closes fire shutter after commissioning");
    expect(!out.bay_sscb_close_cmd && out.bay_sscb_open_cmd, "SSCB MUST remain OPEN until fire shutter is closed!");

    in.shutter_closed_confirmed = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::outrigger_retract && out.outrigger_retract_cmd, "retracts outriggers after shutter closed");
    expect(out.bay_sscb_close_cmd && !out.bay_sscb_open_cmd, "re-closes SSCB only AFTER shutter closed & commissioning passed");

    in.outriggers_deployed = false;
    in.outriggers_stowed = true;
    in.outrigger_left_load_n = 0.0;
    in.outrigger_right_load_n = 0.0;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::complete && out.mission_record_ready, "completes swap mission");

    in.start_request = false;
    in.reset_request = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::idle, "resets cleanly to idle");
  }

  // 4. Round 1 C3 regressions: zero 1-tick bypasses on wheel/outrigger, hot-mate, extended carriage shutter close, zero sscb_trip_us
  {
    // 4a. Starting nav_approach with outriggers already down faults immediately with ZERO 1-tick drive
    Rig4SpineController ctrl{};
    auto in = safe_nav_inputs();
    in.outriggers_stowed = false;
    in.outriggers_deployed = true;
    in.start_request = true;
    auto out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::fault && out.fault == Rig4Fault::wheel_outrigger_interlock && !out.wheel_drive_enable,
           "start with outriggers down faults immediately with zero 1-tick drive");

    // 4b. Rolling into bay (> 0.01 m/s) blocks outrigger deploy
    Rig4SpineController ctrl2{};
    auto in2 = safe_nav_inputs();
    in2.start_request = true;
    ctrl2.step(in2, 0.1);  // nav_approach
    in2.arrived_at_bay = true;
    in2.wheel_speed_mps = 0.15;
    out = ctrl2.step(in2, 0.1);
    expect(out.state == Rig4State::nav_approach && !out.outrigger_deploy_cmd, "never deploys outriggers while rolling");

    // 4c. Live voltage appearing during manifold_lock faults immediately (no 384 V hot-mate)
    Rig4SpineController ctrl3{};
    auto in3 = safe_nav_inputs();
    in3.start_request = true;
    ctrl3.step(in3, 0.1);  // nav
    in3.arrived_at_bay = true;
    ctrl3.step(in3, 0.1);  // outrigger_deploy
    in3.outriggers_stowed = false;
    in3.outriggers_deployed = true;
    in3.outrigger_left_load_n = 900.0;
    in3.outrigger_right_load_n = 900.0;
    ctrl3.step(in3, 0.1);  // prove_dead
    in3.bay_sscb_open_verified = true;
    ctrl3.step(in3, 0.1);  // shutter_open
    in3.shutter_open_confirmed = true;
    ctrl3.step(in3, 0.1);  // manifold_unlock
    in3.manifold_unlocked = true;
    ctrl3.step(in3, 0.1);  // cartridge_extract
    in3.cartridge_swap_complete = true;
    ctrl3.step(in3, 0.1);  // manifold_lock
    in3.residual_bus_v = 384.0;
    out = ctrl3.step(in3, 0.1);
    expect(out.state == Rig4State::fault && out.fault == Rig4Fault::live_bus_voltage_present && !out.manifold_cam_enable,
           "384 V live bus during manifold_lock faults immediately");

    // 4d. Extended carriage blocks shutter_close (cannot slam shutter onto carriage!) & zero sscb_trip_us rejected
    Rig4SpineController ctrl4{};
    auto in4 = safe_nav_inputs();
    in4.start_request = true;
    ctrl4.step(in4, 0.1);
    in4.arrived_at_bay = true;
    ctrl4.step(in4, 0.1);
    in4.outriggers_stowed = false;
    in4.outriggers_deployed = true;
    in4.outrigger_left_load_n = 900.0;
    in4.outrigger_right_load_n = 900.0;
    ctrl4.step(in4, 0.1);
    in4.bay_sscb_open_verified = true;
    ctrl4.step(in4, 0.1);
    in4.shutter_open_confirmed = true;
    ctrl4.step(in4, 0.1);
    in4.manifold_unlocked = true;
    ctrl4.step(in4, 0.1);
    in4.carriage_extension_m = 0.40;
    in4.cartridge_swap_complete = true;
    ctrl4.step(in4, 0.1);  // manifold_lock
    in4.manifold_locked = true;
    ctrl4.step(in4, 0.1);  // post_swap_commission
    in4.commission_measurements_ready = true;
    out = ctrl4.step(in4, 0.1);
    expect(out.state == Rig4State::fault && out.fault == Rig4Fault::carriage_not_stowed && !out.shutter_close_cmd,
           "extended carriage blocks fire shutter close");

    // 4e. Zero sscb_trip_us fails commissioning honestly
    Rig4SpineController ctrl5{};
    auto in5 = safe_nav_inputs();
    in5.start_request = true;
    ctrl5.step(in5, 0.1);
    in5.arrived_at_bay = true;
    ctrl5.step(in5, 0.1);
    in5.outriggers_stowed = false;
    in5.outriggers_deployed = true;
    in5.outrigger_left_load_n = 900.0;
    in5.outrigger_right_load_n = 900.0;
    ctrl5.step(in5, 0.1);
    in5.bay_sscb_open_verified = true;
    ctrl5.step(in5, 0.1);
    in5.shutter_open_confirmed = true;
    ctrl5.step(in5, 0.1);
    in5.manifold_unlocked = true;
    ctrl5.step(in5, 0.1);
    in5.cartridge_swap_complete = true;
    ctrl5.step(in5, 0.1);
    in5.manifold_locked = true;
    ctrl5.step(in5, 0.1);
    in5.commission_measurements_ready = true;
    in5.sscb_trip_us = 0.0;
    out = ctrl5.step(in5, 0.1);
    expect(out.state == Rig4State::fault && out.fault == Rig4Fault::commission_failed && !out.bay_sscb_close_cmd,
           "zero sscb_trip_us rejected by commissioning gate");
  }

  // 5. Round 1 C2 regression: micro-jetter MUST NOT enable pump until hose coupled, AND must depressurize & uncouple before retract
  {
    Rig4SpineController ctrl{};
    auto in = safe_nav_inputs();
    in.mission = Rig4Mission::drain_jetter;
    in.cartridge_mass_kg = 25.0;
    in.drain_flow_restored_pct = 40.0;
    in.drain_hose_coupled = false;
    in.start_request = true;
    ctrl.step(in, 0.1);  // nav
    in.arrived_at_bay = true;
    ctrl.step(in, 0.1);  // outrigger_deploy
    in.outriggers_stowed = false;
    in.outriggers_deployed = true;
    in.outrigger_left_load_n = 500.0;
    in.outrigger_right_load_n = 500.0;
    auto out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::drain_hose_couple && !out.jetter_pump_enable,
           "waits in drain_hose_couple with pump OFF when hose uncoupled");

    in.drain_hose_coupled = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::drain_jetter_active && out.jetter_pump_enable,
           "enables micro-jetter pump ONLY after hose coupled");

    in.jetter_pressure_mpa = 12.0;
    in.drain_flow_restored_pct = 98.0;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::drain_depressurize_uncouple && !out.jetter_pump_enable && !out.outrigger_retract_cmd,
           "enters drain_depressurize_uncouple before retracting outriggers");

    // Stays in depressurize until pressure <= 0.10 MPa AND hose uncoupled
    in.jetter_pressure_mpa = 0.0;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::drain_depressurize_uncouple, "blocks retract while hose still coupled");

    in.drain_hose_coupled = false;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::outrigger_retract && out.outrigger_retract_cmd,
           "retracts outriggers only after depressurized and uncoupled");

    // Uncoupled pressurized line faults immediately
    in.jetter_pressure_mpa = 5.0;
    out = ctrl.step(in, 0.1);
    expect(out.fault == Rig4Fault::jetter_hose_uncoupled, "pressurized uncoupled jetter line faults");
  }

  // 6. Round 1 C3 T10 tow: waits in t10_hitch_and_release with wheels braked until hitch locked & brake released; timeout > 600 s faults
  {
    Rig4SpineController ctrl{};
    auto in = safe_nav_inputs();
    in.mission = Rig4Mission::t10_tow_recovery;
    in.start_request = true;
    auto out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::prove_dead_loto && !out.wheel_drive_enable, "T10 starts with prove-dead LOTO");

    in.bay_sscb_open_verified = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::t10_hitch_and_release && !out.wheel_drive_enable && !out.tow_winch_enable,
           "waits in t10_hitch_and_release with wheels & winch disabled before hitch locked");

    in.tow_hitch_locked = true;
    in.tow_brake_released = true;
    out = ctrl.step(in, 0.1);
    expect(out.state == Rig4State::t10_tow_active && out.tow_winch_enable && out.wheel_drive_enable,
           "enables tow drive/winch ONLY after hitch locked & stranded brake released");

    in.tow_arrived_safe_dock = true;
    out = ctrl.step(in, 260.0);
    expect(out.state == Rig4State::complete && out.mission_record_ready, "completes T10 tow inside 600 s");

    in.start_request = false;
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.tow_arrived_safe_dock = false;
    in.start_request = true;
    ctrl.step(in, 0.1);  // prove_dead
    ctrl.step(in, 0.1);  // t10_hitch_and_release
    ctrl.step(in, 0.1);  // t10_tow_active
    out = ctrl.step(in, 601.0);
    expect(out.fault == Rig4Fault::tow_traction_or_timeout, "T10 tow > 600 s faults");
  }

  // 7. Cartridge overload (> 250 kg), >100% flow telemetry, >18 MPa overpressure, shutter jam, cam overload, bumper, NaN, dt<=0
  {
    Rig4SpineController ctrl{};
    auto in = safe_nav_inputs();
    in.cartridge_mass_kg = 275.0;
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::cartridge_overload, "cartridge > 250 kg emits cartridge_overload");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.drain_flow_restored_pct = 110.0;
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::invalid_telemetry, "flow > 100% rejected");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.drain_hose_coupled = true;
    in.jetter_pressure_mpa = 19.0;
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::jetter_overpressure, ">18 MPa jetter faults");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.shutter_jammed = true;
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::fire_shutter_jam, "shutter jam faults");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.cam_force_n = 125.0;
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::manifold_cam_overload, "cam force > 120 N faults");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.aisle_bumpers_clear = false;
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::aisle_obstacle_contact, "bumper contact faults");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    in.residual_bus_v = std::nan("");
    expect(ctrl.step(in, 0.1).fault == Rig4Fault::invalid_telemetry, "NaN telemetry faults");

    in = safe_nav_inputs();
    in.reset_request = true;
    ctrl.step(in, 0.1);
    in.reset_request = false;
    expect(ctrl.step(in, -0.1).fault == Rig4Fault::invalid_telemetry, "negative dt faults");
  }

  std::cout << "PASS: acms_v2_rig4_spine_maintenance_tests (" << checks_passed << " checks)\n";
  return 0;
}

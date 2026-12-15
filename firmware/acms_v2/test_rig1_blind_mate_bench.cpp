// SPDX-License-Identifier: Apache-2.0
// Portable C++17 host unit tests for ACMS-V2 Rig 1 MANIFOLD-6S 1,000-cycle blind-mate bench sequencer.
#include "rig1_blind_mate_bench.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>

namespace {

using oce::acms_v2::Rig1BenchController;
using oce::acms_v2::Rig1Config;
using oce::acms_v2::Rig1Fault;
using oce::acms_v2::Rig1Inputs;
using oce::acms_v2::Rig1Outputs;
using oce::acms_v2::Rig1State;

int g_checks = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

Rig1Inputs safe_base() {
  Rig1Inputs in{};
  in.estop_released = true;
  in.enclosure_closed = true;
  in.hipot_interlock_closed = true;
  in.drip_pan_ok = true;
  in.stage_at_home = true;
  in.axial_force_n = 0.0;
  in.cam_force_n = 0.0;
  in.hydronic_pressure_kpa = 0.0;
  in.air_pressure_pa = 0.0;
  in.pe_resistance_ohm = 0.04;
  in.sscb_trip_us = 45.0;
  in.insulation_mohm = 450.0;
  return in;
}

void to_idle(Rig1BenchController& c) {
  Rig1Inputs in = safe_base();
  in.reset_request = true;
  Rig1Outputs o1 = c.step(in, 0.05);
  check(o1.state == Rig1State::homing && !o1.record_ready && o1.hydronic_bleed_open,
        "reset enters homing with bleed open and no record_ready");
  in.reset_request = false;
  Rig1Outputs o2 = c.step(in, 0.05);
  check(o2.state == Rig1State::idle && !o2.record_ready, "homing transitions cleanly to idle");
}

}  // namespace

int main() {
  // 1. Invalid configuration rejected (including combined corner+yaw > 11 mm cone capture)
  bool threw = false;
  try {
    Rig1Config bad{};
    bad.target_dx_mm = 15.0;  // > 10 mm envelope
    Rig1BenchController c(bad);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "offset > 10 mm must throw");

  threw = false;
  try {
    Rig1Config bad{};
    bad.target_dx_mm = 10.0;
    bad.target_dy_mm = 10.0;
    bad.target_dyaw_deg = 2.0;  // 20.33 mm corner shift > 11 mm capture
    Rig1BenchController c(bad);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "combined corner+yaw > 11 mm cone capture must throw");

  threw = false;
  try {
    Rig1Config bad{};
    bad.proof_target_kpa = 1000.0;  // >= max_proof_pressure_kpa
    Rig1BenchController c(bad);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "proof target >= max proof pressure must throw");

  // 2. Startup is fail-closed with bleed open, hipot/SSCB off
  Rig1BenchController ctl;
  Rig1Outputs out = ctl.step(Rig1Inputs{}, 0.05);
  check(out.state == Rig1State::fault && out.hydronic_bleed_open && !out.hipot_500v_enable && !out.sscb_close_cmd,
        "fresh Rig 1 controller fails closed");

  // 3. Reset blocked while pressurized or door open
  {
    Rig1Inputs in = safe_base();
    in.reset_request = true;
    in.hydronic_pressure_kpa = 120.0;
    ctl.step(in, 0.05);
    check(ctl.state() == Rig1State::fault, "reset refused while pressurized");
    in.hydronic_pressure_kpa = 0.0;
    in.enclosure_closed = false;
    ctl.step(in, 0.05);
    check(ctl.state() == Rig1State::fault, "reset refused while enclosure open");
  }
  to_idle(ctl);

  // 4. Full nominal blind-mate + proof + air + zero-arc SSCB + weigh cycle
  {
    Rig1Inputs in = safe_base();
    ctl.step(in, 0.05);  // establish start low
    in.start_request = true;
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::stage_offset && out.stage_drive_enable, "enters stage_offset");

    in.start_request = false;
    in.stage_at_home = false;
    in.stage_at_offset = true;
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::approach_cone, "enters approach_cone");

    in.axial_force_n = 48.0;
    in.pe_ground_made = true;
    in.cone_seated = true;
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::cam_latch && out.cam_actuator_enable, "cone seated with PE ground enters cam_latch");

    in.cam_force_n = 68.0;
    in.power_blades_made = true;
    in.pilot_made = true;
    in.cam_locked = true;
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::electrical_verify && out.hipot_500v_enable && !out.sscb_close_cmd,
          "cam locked enters 500V DC electrical_verify with SSCB open");

    for (int i = 0; i < 6; ++i) out = ctl.step(in, 0.05);  // 0.30 s >= 0.25 s electrical dwell
    check(out.state == Rig1State::proof_pressure && out.hydronic_proof_pump_enable &&
              !out.hipot_500v_enable && !out.sscb_close_cmd,
          "good PE & insulation dwell advances to 900 kPa proof_pressure with SSCB open");

    // Ramp time at 400 kPa must NOT count toward 2.0 s proof hold (H3)
    in.hydronic_pressure_kpa = 400.0;
    for (int i = 0; i < 50; ++i) out = ctl.step(in, 0.05);  // 2.5 s ramp below band
    check(out.state == Rig1State::proof_pressure, "ramp time below target does not satisfy proof hold");
    in.hydronic_pressure_kpa = 900.0;
    out = ctl.step(in, 0.05);  // single tick at 900 kPa must NOT pass immediately
    check(out.state == Rig1State::proof_pressure, "single tick at target pressure does not pass proof hold");
    for (int i = 0; i < 45; ++i) out = ctl.step(in, 0.05);  // > 2.0 s sustained at 900 kPa
    check(out.state == Rig1State::air_leak_test && out.air_blower_enable && !out.hydronic_proof_pump_enable,
          "sustained 900 kPa proof hold advances to +/-500 Pa air_leak_test");

    in.hydronic_pressure_kpa = 600.0;
    in.air_pressure_pa = 500.0;
    for (int i = 0; i < 25; ++i) out = ctl.step(in, 0.05);
    check(out.state == Rig1State::pilot_unmate_sscb && out.cam_actuator_enable && out.sscb_close_cmd,
          "air leak hold advances to pilot_unmate_sscb with SSCB closed for pilot-break verification");

    in.pilot_made = false;
    in.sscb_trip_us = 48.0;
    in.cam_locked = false;
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::retract_weigh && out.retract_to_home && out.hydronic_bleed_open &&
              !out.sscb_close_cmd,
          "<100 us SSCB trip & unlatch advances to retract_weigh with SSCB open");

    in.power_blades_made = false;
    in.pe_ground_made = false;
    in.cone_seated = false;
    in.hydronic_pressure_kpa = 0.0;
    in.stage_at_home = true;
    in.spill_weigh_complete = true;
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::complete && out.record_ready, "retract & gravimetric weigh completes with record_ready");
    out = ctl.step(in, 0.05);
    check(out.state == Rig1State::idle && !out.record_ready, "complete returns to idle");
  }

  // 5. Fault injection: PE sequence violation (power made before PE ground)
  {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    c.step(in, 0.05);
    in.start_request = true;
    c.step(in, 0.05);
    in.start_request = false;
    in.stage_at_offset = true;
    c.step(in, 0.05);  // approach_cone
    in.power_blades_made = true;
    in.pe_ground_made = false;
    out = c.step(in, 0.05);
    check(out.state == Rig1State::fault && out.fault == Rig1Fault::sequence_pe_violation,
          "power before PE ground latches sequence_pe_violation");
  }

  // 6. Fault injection: axial force > 120 N, cam force > 120 N, drip pan overflow, proof overpressure > 950 kPa
  for (int mode = 0; mode < 4; ++mode) {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    c.step(in, 0.05);
    in.start_request = true;
    c.step(in, 0.05);
    in.start_request = false;
    if (mode == 0) in.axial_force_n = 125.0;
    if (mode == 1) in.cam_force_n = 125.0;
    if (mode == 2) in.drip_pan_ok = false;
    if (mode == 3) in.hydronic_pressure_kpa = 960.0;
    out = c.step(in, 0.05);
    const Rig1Fault exp = mode == 0 ? Rig1Fault::axial_force_exceeded
                        : mode == 1 ? Rig1Fault::cam_force_exceeded
                        : mode == 2 ? Rig1Fault::drip_pan_overflow
                                    : Rig1Fault::proof_overpressure;
    check(out.state == Rig1State::fault && out.fault == exp && out.hydronic_bleed_open && !out.hipot_500v_enable,
          "injected hazard latches expected fault and bleeds safe");
  }

  // 7. Fault injection: hipot interlock open, low insulation (<100 MOhm), slow SSCB trip (>=100 us), NaN
  {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    c.step(in, 0.05);
    in.start_request = true;
    c.step(in, 0.05);
    in.start_request = false;
    in.stage_at_offset = true;
    c.step(in, 0.05);
    in.pe_ground_made = true;
    in.cone_seated = true;
    c.step(in, 0.05);
    in.power_blades_made = true;
    in.pilot_made = true;
    in.cam_locked = true;
    c.step(in, 0.05);  // electrical_verify
    in.insulation_mohm = 45.0;
    out = c.step(in, 0.05);
    check(out.state == Rig1State::fault && out.fault == Rig1Fault::insulation_low,
          "insulation < 100 MOhm latches insulation_low");
  }
  {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    c.step(in, 0.05);
    in.start_request = true;
    c.step(in, 0.05);
    in.start_request = false;
    in.stage_at_offset = true;
    c.step(in, 0.05);
    in.pe_ground_made = true;
    in.cone_seated = true;
    c.step(in, 0.05);
    in.power_blades_made = true;
    in.pilot_made = true;
    in.cam_locked = true;
    c.step(in, 0.05);  // electrical_verify
    for (int i = 0; i < 6; ++i) c.step(in, 0.05);  // proof_pressure
    in.hydronic_pressure_kpa = 900.0;
    for (int i = 0; i < 45; ++i) c.step(in, 0.05);
    in.hydronic_pressure_kpa = 600.0;
    in.air_pressure_pa = 500.0;
    for (int i = 0; i < 25; ++i) c.step(in, 0.05);  // pilot_unmate_sscb
    in.pilot_made = false;
    in.sscb_trip_us = 120.0;  // >= 100 us ceiling!
    out = c.step(in, 0.05);
    check(out.state == Rig1State::fault && out.fault == Rig1Fault::sscb_trip_too_slow,
          "SSCB trip >= 100 us latches sscb_trip_too_slow");
  }
  // 8. H1: hipot interlock open prevents hipot_500v_enable on entry tick
  {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    c.step(in, 0.05);
    in.start_request = true;
    c.step(in, 0.05);
    in.start_request = false;
    in.stage_at_offset = true;
    c.step(in, 0.05);
    in.pe_ground_made = true;
    in.cone_seated = true;
    c.step(in, 0.05);
    in.hipot_interlock_closed = false;
    in.power_blades_made = true;
    in.pilot_made = true;
    in.cam_locked = true;
    out = c.step(in, 0.05);
    check(out.state == Rig1State::fault && out.fault == Rig1Fault::hipot_interlock_open && !out.hipot_500v_enable,
          "open hipot interlock faults immediately with zero hipot_500v_enable ticks");
  }
  // 9. H2: jammed cam after pilot break must time out in pilot_unmate_sscb
  {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    c.step(in, 0.05);
    in.start_request = true;
    c.step(in, 0.05);
    in.start_request = false;
    in.stage_at_offset = true;
    c.step(in, 0.05);
    in.pe_ground_made = true;
    in.cone_seated = true;
    c.step(in, 0.05);
    in.power_blades_made = true;
    in.pilot_made = true;
    in.cam_locked = true;
    c.step(in, 0.05);
    for (int i = 0; i < 6; ++i) c.step(in, 0.05);
    in.hydronic_pressure_kpa = 900.0;
    for (int i = 0; i < 45; ++i) c.step(in, 0.05);
    in.hydronic_pressure_kpa = 600.0;
    in.air_pressure_pa = 500.0;
    for (int i = 0; i < 25; ++i) c.step(in, 0.05);  // pilot_unmate_sscb
    in.pilot_made = false;
    in.sscb_trip_us = 45.0;
    in.cam_locked = true;  // cam jammed!
    bool timed_out = false;
    for (int i = 0; i < 400 && !timed_out; ++i) {
      out = c.step(in, 0.05);
      timed_out = (out.state == Rig1State::fault && out.fault == Rig1Fault::stage_timeout);
    }
    check(timed_out, "jammed cam after pilot break latches stage_timeout");
  }
  // 10. H4: homing while cam_locked commands cam unlatch first, never stage retract
  {
    Rig1BenchController c;
    Rig1Inputs in = safe_base();
    in.cam_locked = true;
    in.stage_at_home = false;
    in.reset_request = true;
    out = c.step(in, 0.05);
    check(out.state == Rig1State::homing && out.cam_actuator_enable && !out.stage_drive_enable && !out.retract_to_home,
          "homing with cam locked unlatches cam first without pulling Z stage");
    in.reset_request = false;
    in.cam_locked = false;
    out = c.step(in, 0.05);
    check(out.state == Rig1State::homing && !out.cam_actuator_enable && out.stage_drive_enable && out.retract_to_home,
          "homing engages Z retract only after cam unlocks");
    in.stage_at_home = true;
    out = c.step(in, 0.05);
    check(out.state == Rig1State::idle, "unlocked stage at home completes homing to idle");
  }
  {
    Rig1BenchController c;
    to_idle(c);
    Rig1Inputs in = safe_base();
    in.axial_force_n = std::nan("");
    out = c.step(in, 0.05);
    check(out.state == Rig1State::fault && out.fault == Rig1Fault::invalid_telemetry,
          "NaN axial force latches invalid_telemetry");
  }

  std::cout << "ACMS-V2 Rig 1 blind-mate bench host tests passed (" << g_checks << " checks).\n";
  return 0;
}

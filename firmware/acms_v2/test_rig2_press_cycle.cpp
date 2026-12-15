// SPDX-License-Identifier: Apache-2.0
// Portable C++17 host unit tests for the ACMS-V2 Rig 2 bench coupon press-cycle sequencer.
#include "rig2_press_cycle.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>

namespace {

using oce::acms_v2::BlockReason;
using oce::acms_v2::PressConfig;
using oce::acms_v2::PressCycleController;
using oce::acms_v2::PressFault;
using oce::acms_v2::PressInputs;
using oce::acms_v2::PressOutputs;
using oce::acms_v2::PressState;

int g_checks = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    std::cerr << "FAIL: " << msg << "\n";
    std::exit(1);
  }
}

PressInputs safe_inputs() {
  PressInputs in{};
  in.estop_released = true;
  in.guard_closed = true;
  in.curtain_clear = true;
  in.die_pressure_mpa = 0.0;
  in.stroke_mm = 0.0;
  in.fill_depth_mm = 195.0;
  in.fill_mass_kg = 7.425;
  in.eject_travel_mm = 0.0;
  in.eject_force_kn = 0.0;
  in.ram_home = true;
  in.wedge_pos_mm = 0.0;
  in.wedge_release_force_kn = 0.0;
  in.wedge_released = false;
  return in;
}

// Bring a fresh controller (fail-closed fault) to idle through the mandatory homing path.
void to_idle(PressCycleController& c) {
  PressInputs in = safe_inputs();
  in.reset_request = true;
  PressOutputs o1 = c.step(in, 0.01);
  check(c.state() == PressState::homing && !o1.record_ready, "reset enters homing without record_ready");
  in.reset_request = false;
  PressOutputs o2 = c.step(in, 0.01);
  check(c.state() == PressState::idle && !o2.record_ready, "home ram transitions homing -> idle without spurious record_ready");
}

PressOutputs run_until(PressCycleController& c, PressInputs in, PressState target, double max_s, double dt = 0.05) {
  PressOutputs out{};
  for (double t = 0.0; t < max_s; t += dt) {
    // Ideal hydraulics: measured pressure tracks the commanded setpoint.
    out = c.step(in, dt);
    in.die_pressure_mpa = out.pressure_setpoint_mpa;
    in.stroke_mm = out.pressure_setpoint_mpa / 20.0 * 45.0;
    if (c.state() == PressState::eject) {
      in.eject_travel_mm += 20.0 * dt;
      in.eject_force_kn = 40.0;
    }
    if (c.state() == PressState::retract) in.ram_home = true;
    if (c.state() == target) return out;
  }
  return out;
}

}  // namespace

int main() {
  // 1. Invalid configuration is rejected.
  bool threw = false;
  try {
    PressConfig bad{};
    bad.target_pressure_mpa = 40.0;
    PressCycleController c(bad);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "target pressure above 25 MPa must throw");
  threw = false;
  try {
    PressConfig bad{};
    bad.ramp_rate_mpa_per_s = std::nan("");
    PressCycleController c(bad);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "NaN ramp rate must throw");

  // 2. A fresh controller is fail-closed and dumps to tank.
  PressCycleController ctl;
  PressOutputs out = ctl.step(PressInputs{}, 0.01);
  check(out.state == PressState::fault && out.dump_to_tank && !out.hydraulic_enable, "fresh controller fails closed");
  check(!out.ram_advance && !out.eject_advance && !out.ram_retract, "fault drives no ram motion");

  // 3. Reset is refused while a permissive is missing and while pressure remains.
  PressInputs in = safe_inputs();
  in.reset_request = true;
  in.guard_closed = false;
  ctl.step(in, 0.01);
  check(ctl.state() == PressState::fault, "reset refused with guard open");
  in.guard_closed = true;
  in.die_pressure_mpa = 5.0;
  ctl.step(in, 0.01);
  check(ctl.state() == PressState::fault, "reset refused with trapped pressure");
  in.die_pressure_mpa = 0.0;
  in.start_request = true;
  ctl.step(in, 0.01);
  check(ctl.state() == PressState::fault, "reset refused while start is held");
  in.start_request = false;
  to_idle(ctl);

  // 4. Start is blocked by out-of-tolerance fill depth and mass, and by a missing reading.
  in = safe_inputs();
  ctl.step(in, 0.01);  // start low establishes the rising-edge latch
  in.start_request = true;
  in.fill_depth_mm = 190.0;
  out = ctl.step(in, 0.01);
  check(out.state == PressState::idle && out.blocked == BlockReason::fill_depth_out_of_tolerance, "fill depth blocks start");
  in.fill_depth_mm = 195.0;
  in.fill_mass_kg = 7.0;
  out = ctl.step(in, 0.01);
  check(out.blocked == BlockReason::fill_mass_out_of_tolerance, "fill mass blocks start");
  in.fill_mass_kg = std::nan("");
  out = ctl.step(in, 0.01);
  check(out.state == PressState::idle && out.blocked == BlockReason::permissive_missing, "missing fill reading blocks start");

  // 5. A good fill starts the ramp; the setpoint is rate limited.
  in.fill_mass_kg = 7.425;
  out = ctl.step(in, 0.1);
  check(out.state == PressState::ramp && out.ram_advance && out.hydraulic_enable && !out.dump_to_tank, "good fill starts ramp");
  check(std::fabs(out.pressure_setpoint_mpa - 0.0) < 1e-9, "ramp begins at zero setpoint");
  out = ctl.step(in, 0.1);
  check(std::fabs(out.pressure_setpoint_mpa - 0.2) < 1e-9, "setpoint follows 2 MPa/s ramp rate");

  // 6. Full nominal cycle with ideal hydraulics.
  PressCycleController nominal;
  to_idle(nominal);
  PressInputs run = safe_inputs();
  nominal.step(run, 0.05);
  run.start_request = true;
  out = run_until(nominal, run, PressState::dwell, 20.0);
  check(out.state == PressState::dwell, "ramp reaches dwell");
  check(std::fabs(out.pressure_setpoint_mpa - 20.0) < 1e-9, "dwell holds the 20 MPa setpoint");
  run.start_request = false;
  PressInputs dwell_in = safe_inputs();
  dwell_in.die_pressure_mpa = 20.0;
  dwell_in.stroke_mm = 45.0;
  for (int i = 0; i < 40; ++i) nominal.step(dwell_in, 0.1);  // 4 s of dwell, shorter than 5 s
  check(nominal.state() == PressState::dwell, "dwell lasts the configured time");
  for (int i = 0; i < 12; ++i) nominal.step(dwell_in, 0.1);
  check(nominal.state() == PressState::unload, "dwell completes into unload");
  PressInputs unload_in = safe_inputs();
  unload_in.die_pressure_mpa = 0.0;
  unload_in.stroke_mm = 0.0;
  out = run_until(nominal, unload_in, PressState::eject, 30.0);
  check(out.state == PressState::eject && out.eject_advance && !out.ram_advance, "unload completes into eject");
  PressInputs eject_in = unload_in;
  eject_in.eject_travel_mm = 0.0;
  eject_in.eject_force_kn = 40.0;
  out = run_until(nominal, eject_in, PressState::retract, 30.0);
  check(out.state == PressState::retract && out.ram_retract, "eject completes into retract");
  PressInputs home_in = unload_in;
  home_in.ram_home = true;
  out = nominal.step(home_in, 0.05);
  check(out.state == PressState::complete && out.record_ready && out.dump_to_tank, "cycle completes with a log record ready");
  out = nominal.step(home_in, 0.05);
  check(out.state == PressState::idle && !out.record_ready, "controller returns to idle");

  // 7. Protective permissives latch a fault in every active state.
  struct Case {
    const char* name;
    PressFault expected;
  };
  for (int variant = 0; variant < 3; ++variant) {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    c.step(r, 0.05);
    check(c.state() == PressState::ramp, "variant run enters ramp");
    PressInputs bad = r;
    bad.start_request = false;
    if (variant == 0) bad.estop_released = false;
    if (variant == 1) bad.guard_closed = false;
    if (variant == 2) bad.curtain_clear = false;
    out = c.step(bad, 0.05);
    const PressFault expected = variant == 0 ? PressFault::estop : (variant == 1 ? PressFault::guard_open : PressFault::curtain_blocked);
    check(out.state == PressState::fault && out.fault == expected && out.dump_to_tank, "permissive loss latches fault and dumps");
    check(out.pressure_setpoint_mpa == 0.0 && !out.ram_advance, "fault zeroes setpoint and ram command");
  }

  // 8. Overpressure, overtravel, NaN telemetry, stall and pressure loss fault.
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    c.step(r, 0.05);
    r.die_pressure_mpa = 22.0;
    out = c.step(r, 0.05);
    check(out.fault == PressFault::overpressure, "overpressure above 105 percent latches");
  }
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    c.step(r, 0.05);
    r.stroke_mm = 60.0;
    out = c.step(r, 0.05);
    check(out.fault == PressFault::stroke_overtravel, "stroke overtravel latches");
  }
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    c.step(r, 0.05);
    r.die_pressure_mpa = std::nan("");
    out = c.step(r, 0.05);
    check(out.fault == PressFault::invalid_telemetry, "NaN pressure latches invalid telemetry");
  }
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    bool stalled = false;
    for (int i = 0; i < 1000 && !stalled; ++i) {
      out = c.step(r, 0.05);  // measured pressure never rises
      stalled = out.fault == PressFault::ramp_stall;
    }
    check(stalled, "pressure that never rises latches ramp stall");
  }
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    out = run_until(c, r, PressState::dwell, 20.0);
    check(out.state == PressState::dwell, "setup reaches dwell");
    PressInputs sag = safe_inputs();
    sag.die_pressure_mpa = 15.0;
    sag.stroke_mm = 45.0;
    bool lost = false;
    for (int i = 0; i < 40 && !lost; ++i) {
      out = c.step(sag, 0.1);
      lost = out.fault == PressFault::pressure_loss;
    }
    check(lost, "sustained pressure sag latches pressure loss");
  }

  // 9. Eject force limit and eject stall.
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    run_until(c, r, PressState::eject, 60.0);
    PressInputs e = safe_inputs();
    e.eject_force_kn = 200.0;
    out = c.step(e, 0.05);
    check(out.fault == PressFault::eject_force_exceeded, "eject force above 150 kN latches");
  }
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    run_until(c, r, PressState::eject, 60.0);
    PressInputs e = safe_inputs();
    e.eject_force_kn = 10.0;
    bool stalled = false;
    for (int i = 0; i < 1000 && !stalled; ++i) stalled = c.step(e, 0.05).fault == PressFault::eject_stall;
    check(stalled, "ejector that never travels latches eject stall");
  }

  // 10. A held start request cannot restart a cycle without a fresh rising edge.
  {
    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    r.start_request = true;
    out = c.step(r, 0.05);
    check(out.state == PressState::idle, "start held through reset does not auto-start");
  }

  // 11. Invalid dt is rejected.
  threw = false;
  try {
    ctl.step(safe_inputs(), 0.0);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  check(threw, "non-positive dt must throw");

  // 12. Rig 2B adjustable-wall wedge trim & post-unload wall-release nominal cycle.
  {
    PressConfig cfg2b{};
    cfg2b.adjustable_wall_enabled = true;
    cfg2b.wedge_trim_target_mm = -2.40;
    PressCycleController c2b(cfg2b);
    to_idle(c2b);
    PressInputs r = safe_inputs();
    r.wedge_pos_mm = 0.0;
    c2b.step(r, 0.05);
    r.start_request = true;
    out = c2b.step(r, 0.05);
    check(out.state == PressState::wedge_position && out.wedge_trim_enable && out.dump_to_tank,
          "Rig 2B enters unloaded wedge_position first");
    check(std::fabs(out.wedge_position_cmd_mm - (-2.40)) < 1e-9, "wedge command matches trim target");
    r.start_request = false;
    r.wedge_pos_mm = -2.39;
    out = c2b.step(r, 0.05);
    check(out.state == PressState::ramp && !out.wedge_trim_enable, "settled wedge locks and enters ramp");
    out = run_until(c2b, r, PressState::wall_release, 40.0);
    check(out.state == PressState::wall_release && out.wedge_release_enable && !out.eject_advance,
          "Rig 2B enters post-unload wall_release before eject");
    PressInputs rel = safe_inputs();
    rel.wedge_release_force_kn = 23.3;  // two-face breakaway inside 40 kN cylinder rating
    rel.wedge_released = true;
    out = c2b.step(rel, 0.05);
    check(out.state == PressState::eject && !out.wedge_release_enable && out.eject_advance,
          "completed wall release unlocks low-force eject");
  }

  // 13. Rig 2B fails closed on wedge trim under pressure and wedge jam force > 40 kN.
  {
    PressConfig cfg2b{};
    cfg2b.adjustable_wall_enabled = true;
    cfg2b.wedge_trim_target_mm = 1.50;
    PressCycleController c2b(cfg2b);
    to_idle(c2b);
    PressInputs r = safe_inputs();
    c2b.step(r, 0.05);
    r.start_request = true;
    c2b.step(r, 0.05);
    r.start_request = false;
    r.die_pressure_mpa = 2.0;  // pressure present during wedge_position
    out = c2b.step(r, 0.05);
    check(out.state == PressState::fault && out.fault == PressFault::wedge_under_load,
          "wedge trim under pressure latches wedge_under_load");
  }
  {
    PressConfig cfg2b{};
    cfg2b.adjustable_wall_enabled = true;
    cfg2b.wedge_trim_target_mm = 0.0;
    PressCycleController c2b(cfg2b);
    to_idle(c2b);
    PressInputs r = safe_inputs();
    c2b.step(r, 0.05);
    r.start_request = true;
    c2b.step(r, 0.05);
    r.start_request = false;
    c2b.step(r, 0.05);  // wedge at 0.0 -> ramp
    run_until(c2b, r, PressState::wall_release, 40.0);
    PressInputs jam = safe_inputs();
    jam.wedge_release_force_kn = 42.0;  // exceeds 40 kN cylinder limit
    out = c2b.step(jam, 0.05);
    check(out.state == PressState::fault && out.fault == PressFault::wedge_jam,
          "wedge release force > 40 kN latches wedge_jam");
  }
  // 14. H5: dwell overtravel, negative eject force, ram_home start guard, unload >= target ctor, wedge slip in dwell
  {
    bool bad_unload = false;
    try {
      PressConfig bad{};
      bad.unload_complete_mpa = 20.0;  // >= target_pressure_mpa
      PressCycleController c(bad);
    } catch (const std::invalid_argument&) {
      bad_unload = true;
    }
    check(bad_unload, "unload_complete_mpa >= target_pressure_mpa must throw");

    PressCycleController c;
    to_idle(c);
    PressInputs r = safe_inputs();
    c.step(r, 0.05);
    r.start_request = true;
    r.ram_home = false;
    out = c.step(r, 0.05);
    check(out.state == PressState::idle && out.blocked == BlockReason::permissive_missing,
          "ram_home=false blocks cycle start");
    r.ram_home = true;
    out = run_until(c, r, PressState::dwell, 20.0);
    check(out.state == PressState::dwell, "reaches dwell for overtravel check");
    PressInputs creep = safe_inputs();
    creep.die_pressure_mpa = 20.0;
    creep.stroke_mm = 58.0;  // > max_stroke_mm during dwell
    out = c.step(creep, 0.05);
    check(out.fault == PressFault::stroke_overtravel, "dwell stroke overtravel latches fault");

    PressCycleController ce;
    to_idle(ce);
    PressInputs re = safe_inputs();
    ce.step(re, 0.05);
    re.start_request = true;
    run_until(ce, re, PressState::eject, 60.0);
    PressInputs neg_e = safe_inputs();
    neg_e.eject_force_kn = -5.0;
    out = ce.step(neg_e, 0.05);
    check(out.fault == PressFault::invalid_telemetry, "negative eject force latches invalid_telemetry");

    PressConfig cfg2b{};
    cfg2b.adjustable_wall_enabled = true;
    PressCycleController cw(cfg2b);
    to_idle(cw);
    PressInputs rw = safe_inputs();
    cw.step(rw, 0.05);
    rw.start_request = true;
    cw.step(rw, 0.05);  // wedge_position (even before fill verified)
    rw.start_request = false;
    cw.step(rw, 0.05);  // wedge seated + fill OK -> ramp
    rw.wedge_released = true;  // slip under load!
    out = cw.step(rw, 0.05);
    check(out.fault == PressFault::wedge_under_load, "wedge release slip during ramp latches wedge_under_load");
  }
  {
    bool bad_trim = false;
    try {
      PressConfig bad{};
      bad.wedge_trim_target_mm = 25.0;  // > 15 mm limit
      PressCycleController c(bad);
    } catch (const std::invalid_argument&) {
      bad_trim = true;
    }
    check(bad_trim, "wedge trim target > 15 mm must throw");
  }

  std::cout << "ACMS-V2 Rig 2 press cycle host tests passed (" << g_checks << " checks).\n";
  return 0;
}

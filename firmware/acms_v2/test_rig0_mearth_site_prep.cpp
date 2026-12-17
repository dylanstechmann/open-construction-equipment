// SPDX-License-Identifier: Apache-2.0
// Strict C++17 host tests for non-safety-rated ACMS-V2 Rig 0 M-EARTH site-prep sequencer.

#include "rig0_mearth_site_prep.hpp"

#include <iostream>
#include <limits>

using namespace acms_v2;

namespace {

int g_checks = 0;
int g_fails = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    ++g_fails;
    std::cerr << "FAIL: " << msg << "\n";
  }
}

void complete_gpr_scan(Rig0MEarthSiteSequencer& seq) {
  Rig0Inputs in{};
  in.mode_cmd = Rig0Mode::gpr_utility_scan;
  in.gpr_utility_clear = true;
  in.min_utility_dist_m = 2.5;
  auto o = seq.step(in, 0.1);
  check(o.state == Rig0State::gpr_utility_scan && o.gpr_scan_enable && !o.brakes_engaged, "GPR scan active");
  in.gpr_scan_complete = true;
  o = seq.step(in, 0.1);
  check(o.state == Rig0State::idle && o.brakes_engaged, "GPR scan completes safely to idle");
}

void test_utility_exclusion_and_zero_1tick_bypass() {
  // 1. Attempting excavation, breaker, dewatering, helical piling, or plate-load BEFORE GPR scan fails closed (0-tick)
  for (Rig0Mode m : {Rig0Mode::excavate_and_grade, Rig0Mode::rock_breaker_fracture,
                     Rig0Mode::dewater_drawdown, Rig0Mode::helical_pile_drive,
                     Rig0Mode::plate_load_verify}) {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = m;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 3.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::utility_exclusion_breach &&
              o.brakes_engaged && !o.bucket_grade_enable && !o.rock_breaker_enable && !o.helical_auger_enable,
          "blocks ground-engaging mode before GPR utility scan completes");
  }
  // 2. Utility <0.50 m during scan or active excavation trips immediately and clears gpr_verified_
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::excavate_and_grade;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::excavate_and_grade && o.bucket_grade_enable, "excavation authorized after GPR clear");
    in.min_utility_dist_m = 0.35;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::utility_exclusion_breach &&
              o.brakes_engaged && !o.bucket_grade_enable,
          "live <0.50 m utility detection trips safe_hold and engages 3-circuit brakes");
  }
}

void test_slope_rollover_rock_strike_dewater_and_piles() {
  // 1. Cross-slope >12 deg trips slope_rollover_limit immediately even in idle/scan
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::gpr_utility_scan;
    in.roll_deg = 12.8;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::slope_rollover_limit && o.brakes_engaged,
          "cross-slope >12 deg trips rollover cutoff");
  }
  // 2. Auger rock-strike torque >22 kNm trips rock_strike_auger_overload -> reset -> breaker mode succeeds
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::helical_pile_drive;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    in.auger_torque_knm = 16.0;
    in.pto_power_kw = 12.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::helical_pile_drive && o.helical_auger_enable && o.brakes_engaged,
          "helical pile drive active with brakes engaged");

    in.auger_torque_knm = 23.5;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::rock_strike_auger_overload &&
              !o.helical_auger_enable,
          "auger torque >22 kNm rock strike kills PTO immediately");

    // Rising-edge reset -> homing -> idle -> switch to rock_breaker_fracture
    in.auger_torque_knm = 0.0;
    in.mode_cmd = Rig0Mode::none;
    in.reset_cmd = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::homing && o.homing_stow_cmd, "rising-edge reset enters homing");
    in.reset_cmd = false;
    in.implement_stowed = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::idle, "homing returns to idle");

    in.mode_cmd = Rig0Mode::rock_breaker_fracture;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::rock_breaker_fracture && o.rock_breaker_enable && o.brakes_engaged,
          "rock breaker enabled after rock strike");
    in.rock_fractured_done = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::idle && !o.rock_breaker_enable, "rock breaker returns to idle on completion");
  }
  // 3. Dewatering pump dry-run protection & nominal completion (after GPR scan clear)
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::dewater_drawdown;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    in.sump_water_present = true;
    in.pto_power_kw = 2.4;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::dewater_drawdown && o.dewater_pump_enable, "dewatering pump active");
    in.sump_water_present = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::dewater_pump_dry_or_overload &&
              !o.dewater_pump_enable,
          "dry sump immediately cuts dewatering pump");
  }
}

void test_xrf_shutter_nir_organic_reject_and_plate_handover() {
  // 1. NIR/XRF assay approves low-TOC mineral earth and diverts high-TOC peat (>2.0%) or sulfate (>0.50%) to spoil
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::nir_xrf_assay;
    in.hopper_lid_locked = true;
    in.xrf_source_energized = true;
    in.assay_sample_ready = true;
    in.toc_pct = 0.7;
    in.sulfate_pct = 0.12;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::nir_xrf_assay && o.xrf_assay_enable && o.feedstock_approved_cmd &&
              !o.spoil_reject_divert_cmd,
          "approves clean mineral earth for M-PRESS");

    // S6 peat overburden (TOC=8.5% > 2.0%) -> blocks M-PRESS approval and diverts to spoil!
    in.toc_pct = 8.5;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::nir_xrf_assay && !o.feedstock_approved_cmd && o.spoil_reject_divert_cmd,
          "NIR rejects TOC 8.5% peat and diverts to spoil");

    // Opening hopper lid while XRF energized immediately kills XRF and latches xrf_radiation_interlock
    in.hopper_lid_locked = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::xrf_radiation_interlock && !o.xrf_assay_enable,
          "open XRF hopper lid trips xrf_radiation_interlock immediately");
    // E-stop release with stuck-high reset_cmd cannot auto-reset
    in.hopper_lid_locked = true;
    in.xrf_source_energized = false;
    in.mode_cmd = Rig0Mode::none;
    in.estop_clear = false;
    in.reset_cmd = true;
    seq.step(in, 0.1);
    in.estop_clear = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && !o.homing_stow_cmd,
          "held reset_cmd does not auto-reset safe_hold on E-stop release");
  }
  // 2. Plate-load bearing & DCP handover gate: soft soil fails, verified soil achieves site_handover_ready
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::plate_load_verify;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    in.piles_required = true;
    in.pile_torque_verified = false;
    in.plate_bearing_kpa = 240.0;
    in.dcp_mm_per_blow = 10.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::plate_load_verify && o.plate_load_ram_enable, "plate load verify active");
    in.plate_test_complete = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::bearing_or_dcp_failed && !o.site_handover_ready,
          "missing required pile torque verification blocks site_handover_ready");
  }
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::plate_load_verify;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    in.piles_required = true;
    in.pile_torque_verified = true;
    in.plate_bearing_kpa = 225.0;
    in.dcp_mm_per_blow = 11.0;
    seq.step(in, 0.1);
    in.plate_test_complete = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::site_handover_ready && o.site_handover_ready && o.brakes_engaged,
          "verified bearing + DCP + piles authorizes site_handover_ready");
    in.mode_cmd = Rig0Mode::none;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::idle && !o.site_handover_ready, "clears handover to idle");
  }
  // 3. Mid-mission abort, hot-switch reject, NaN telemetry, zero dt_s & invalid config fail closed
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::excavate_and_grade;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    seq.step(in, 0.1);
    in.mode_cmd = Rig0Mode::rock_breaker_fracture;  // Invalid hot switch!
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::invalid_telemetry, "hot mode switch faults");

    Rig0MEarthSiteSequencer seq_nan;
    Rig0Inputs in_nan{};
    in_nan.roll_deg = std::numeric_limits<double>::quiet_NaN();
    o = seq_nan.step(in_nan, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::invalid_telemetry, "NaN telemetry faults");

    Rig0MEarthSiteSequencer seq_dt;
    Rig0Inputs in_dt{};
    o = seq_dt.step(in_dt, 0.0);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::invalid_telemetry, "zero dt_s faults");

    Rig0Config bad{};
    bad.max_roll_deg = 45.0;  // Exceeds 25 deg hard safety config bound
    Rig0MEarthSiteSequencer seq_bad(bad);
    check(seq_bad.state() == Rig0State::safe_hold && seq_bad.fault() == Rig0Fault::invalid_telemetry,
          "invalid Rig0Config fails closed in ctor");
  }
}

void test_adversarial_edge_cases_and_latches() {
  // 1. Zero-1-tick bypass on entering gpr_utility_scan when utility <0.50 m already present
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::gpr_utility_scan;
    in.min_utility_dist_m = 0.25;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::utility_exclusion_breach &&
              o.brakes_engaged && !o.gpr_scan_enable,
          "zero-1-tick utility breach blocks gpr_utility_scan brake release");
  }
  // 2. XRF shutter latch resists reset while lid remains unlocked even if source is de-energized
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::nir_xrf_assay;
    in.hopper_lid_locked = false;
    in.xrf_source_energized = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::xrf_radiation_interlock,
          "XRF open lid trips safe_hold");
    in.mode_cmd = Rig0Mode::none;
    in.xrf_source_energized = false;  // De-energized, but lid STILL unlocked!
    in.reset_cmd = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && !o.homing_stow_cmd,
          "XRF latch blocks reset while hopper lid unlocked");
    in.reset_cmd = false;
    seq.step(in, 0.1);
    in.hopper_lid_locked = true;
    in.reset_cmd = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::homing && o.homing_stow_cmd,
          "XRF latch clears on rising-edge reset once lid locked and source off");
  }
  // 3. Sulfate > 0.50% rejected by NIR/XRF assay
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::nir_xrf_assay;
    in.hopper_lid_locked = true;
    in.assay_sample_ready = true;
    in.toc_pct = 0.5;
    in.sulfate_pct = 0.85;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::nir_xrf_assay && !o.feedstock_approved_cmd && o.spoil_reject_divert_cmd,
          "high sulfate >0.50% diverts to spoil reject");
  }
  // 4. Pitch > 15 deg, dewatering PTO overload > 15 kW, hydraulic overpressure > 23 MPa, invalid enum
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.pitch_deg = 16.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::slope_rollover_limit && o.brakes_engaged,
          "pitch >15 deg trips rollover limit");

    Rig0MEarthSiteSequencer seq_pto;
    complete_gpr_scan(seq_pto);
    Rig0Inputs in_pto{};
    in_pto.mode_cmd = Rig0Mode::dewater_drawdown;
    in_pto.gpr_utility_clear = true;
    in_pto.min_utility_dist_m = 2.5;
    in_pto.sump_water_present = true;
    in_pto.pto_power_kw = 18.0;
    o = seq_pto.step(in_pto, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::dewater_pump_dry_or_overload &&
              !o.dewater_pump_enable,
          "dewatering PTO >15 kW faults closed");
    // Round 1 #2 regression: reset must be blocked while PTO remains overloaded (>15 kW)
    in_pto.mode_cmd = Rig0Mode::none;
    in_pto.reset_cmd = true;
    o = seq_pto.step(in_pto, 0.1);
    check(o.state == Rig0State::safe_hold, "PTO overload blocks safe_hold reset");
    in_pto.reset_cmd = false;
    seq_pto.step(in_pto, 0.1);
    in_pto.pto_power_kw = 0.0;
    in_pto.reset_cmd = true;
    o = seq_pto.step(in_pto, 0.1);
    check(o.state == Rig0State::homing, "PTO overload resets once PTO drops <=15 kW");

    Rig0MEarthSiteSequencer seq_hyd;
    complete_gpr_scan(seq_hyd);
    Rig0Inputs in_hyd{};
    in_hyd.mode_cmd = Rig0Mode::plate_load_verify;
    in_hyd.gpr_utility_clear = true;
    in_hyd.min_utility_dist_m = 2.0;
    in_hyd.hyd_pressure_mpa = 25.0;
    o = seq_hyd.step(in_hyd, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::rock_strike_auger_overload &&
              !o.plate_load_ram_enable,
          "plate load hydraulic overpressure >23 MPa trips safe_hold");

    Rig0MEarthSiteSequencer seq_enum;
    Rig0Inputs in_enum{};
    in_enum.mode_cmd = static_cast<Rig0Mode>(99);
    o = seq_enum.step(in_enum, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::invalid_telemetry,
          "invalid Rig0Mode enum fails closed");
  }
  // 5. Bearing <150 kPa and DCP >15 mm/blow each fail plate_load_verify
  {
    Rig0MEarthSiteSequencer seq_b;
    complete_gpr_scan(seq_b);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::plate_load_verify;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.0;
    in.plate_bearing_kpa = 110.0;
    in.dcp_mm_per_blow = 9.0;
    seq_b.step(in, 0.1);
    in.plate_test_complete = true;
    auto o = seq_b.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::bearing_or_dcp_failed && !o.site_handover_ready,
          "low plate bearing <150 kPa blocks handover");

    Rig0MEarthSiteSequencer seq_d;
    complete_gpr_scan(seq_d);
    in.plate_bearing_kpa = 240.0;
    in.dcp_mm_per_blow = 21.0;
    in.plate_test_complete = false;
    seq_d.step(in, 0.1);
    in.plate_test_complete = true;
    o = seq_d.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::bearing_or_dcp_failed && !o.site_handover_ready,
          "soft DCP >15 mm/blow blocks handover");
  }
  // 6. Mid-mission clean abort to homing & stage timeout
  {
    Rig0MEarthSiteSequencer seq;
    complete_gpr_scan(seq);
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::excavate_and_grade;
    in.gpr_utility_clear = true;
    in.min_utility_dist_m = 2.5;
    seq.step(in, 0.1);
    in.mode_cmd = Rig0Mode::none;
    in.implement_stowed = false;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::homing && o.homing_stow_cmd && o.brakes_engaged,
          "mid-mission mode_cmd=none aborts safely to homing");
    o = seq.step(in, 125.0);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::stage_timeout,
          "homing timeout trips stage_timeout");
  }
  // 7. Round 1 #2 regression: open hopper lid inside nir_xrf_assay latches EVEN with xrf_source_energized=false
  {
    Rig0MEarthSiteSequencer seq;
    Rig0Inputs in{};
    in.mode_cmd = Rig0Mode::nir_xrf_assay;
    in.hopper_lid_locked = true;
    in.xrf_source_energized = false;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig0State::nir_xrf_assay && o.xrf_assay_enable, "assay entered with lid locked");
    in.hopper_lid_locked = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && o.fault == Rig0Fault::xrf_radiation_interlock,
          "open lid in nir_xrf_assay trips xrf_radiation_interlock even with source off");
    in.mode_cmd = Rig0Mode::none;
    in.reset_cmd = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::safe_hold && !o.homing_stow_cmd,
          "latch persists and blocks reset while lid still unlocked");
    in.reset_cmd = false;
    seq.step(in, 0.1);
    in.hopper_lid_locked = true;
    in.reset_cmd = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig0State::homing && o.homing_stow_cmd,
          "latch clears on rising-edge reset once lid is locked");
  }
}

}  // namespace

int main() {
  test_utility_exclusion_and_zero_1tick_bypass();
  test_slope_rollover_rock_strike_dewater_and_piles();
  test_xrf_shutter_nir_organic_reject_and_plate_handover();
  test_adversarial_edge_cases_and_latches();
  if (g_fails != 0) {
    std::cerr << "FAILED: acms_v2_rig0_mearth_site_prep_tests (" << g_fails << "/" << g_checks << ")\n";
    return 1;
  }
  std::cout << "PASS: acms_v2_rig0_mearth_site_prep_tests (" << g_checks << " checks)\n";
  return 0;
}

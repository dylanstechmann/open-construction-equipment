// SPDX-License-Identifier: Apache-2.0
// Strict C++17 host tests for non-safety-rated ACMS-V2 Rig 5 closed-loop room sequencer.

#include "rig5_room_closed_loop.hpp"

#include <cmath>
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

void test_nominal_pt_jack_and_lock() {
  Rig5RoomClosedLoopSequencer seq;
  Rig5Inputs in{};
  in.mission_cmd = Rig5Mission::pt_jack_and_lock;
  in.mset_in_room_zone = true;
  in.wall_alignment_err_mm = 0.18;
  in.anchor_plate_seated = true;

  auto o = seq.step(in, 0.1);
  check(o.state == Rig5State::pt_align_verify && o.mset_motion_enable && !o.pt_jack_extend_cmd,
        "enters pt_align_verify with jack still off");
  o = seq.step(in, 0.1);
  check(o.state == Rig5State::pt_jacking && o.pt_jack_extend_cmd && !o.mserve_motion_enable,
        "enters pt_jacking with M-SERVE disabled");
  in.pt_stress_mpa = 520.8;  // 0.28 f_pu for 2.70 m wall / 2.90 m tendon
  o = seq.step(in, 0.1);
  check(o.state == Rig5State::pt_wedge_lock && !o.pt_jack_extend_cmd, "stops jacking at target 0.28 f_pu");
  in.pt_wedge_locked = true;
  in.pt_jack_retracted = true;
  o = seq.step(in, 0.1);
  check(o.state == Rig5State::complete && o.mission_complete, "completes PT wedge lock while seated load holds");
  in.mission_cmd = Rig5Mission::none;
  o = seq.step(in, 0.1);
  check(o.state == Rig5State::idle && !o.mission_complete, "returns to idle after mission_cmd cleared");
}

void test_pt_safety_interlocks_and_adversarial_bypasses() {
  // 1. Misaligned wall blocks PT jacking
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.85;
    in.anchor_plate_seated = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::pt_align_verify && !o.pt_jack_extend_cmd, "align verify entered safely");
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::wall_alignment_out_of_spec && !o.pt_jack_extend_cmd,
          "misaligned wall trips wall_alignment_out_of_spec");
  }
  // 2. Anchor unseating mid-jacking immediately cuts jack extend
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.12;
    in.anchor_plate_seated = true;
    seq.step(in, 0.1);
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::pt_jacking && o.pt_jack_extend_cmd, "pt_jacking active");
    in.anchor_plate_seated = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::pt_overtension_or_anchor_unseated &&
              !o.pt_jack_extend_cmd,
          "unseated anchor mid-jack cuts extend immediately");
  }
  // 3. C-5 regression: PT jacking overshoot > target + tol trips immediately and cuts extend
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.12;
    in.anchor_plate_seated = true;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.pt_stress_mpa = 620.0;  // Exceeds 520.8 + 20.0 = 540.8 MPa while still below 1,395 MPa global cap
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::pt_overtension_or_anchor_unseated &&
              !o.pt_jack_extend_cmd,
          "C-5: PT overshoot past target+tol trips safe_hold and kills pt_jack_extend_cmd");
  }
  // 4. C-6(2) regression: snapped strand / wedge slip (0 MPa) in pt_wedge_lock MUST fault, NOT complete
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.12;
    in.anchor_plate_seated = true;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.pt_stress_mpa = 520.8;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::pt_wedge_lock, "entered pt_wedge_lock at target preload");
    in.pt_stress_mpa = 0.0;
    in.pt_wedge_locked = true;
    in.pt_jack_retracted = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::pt_overtension_or_anchor_unseated &&
              !o.mission_complete,
          "C-6: snapped tendon / wedge slip during pt_wedge_lock trips fault instead of completing");
  }
  // 5. C-6(3) regression: mid-mission abort (mission_cmd=none) immediately cuts pt_jack_extend_cmd
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.12;
    in.anchor_plate_seated = true;
    in.pt_jack_retracted = false;
    seq.step(in, 0.1);
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::pt_jacking && o.pt_jack_extend_cmd, "entered pt_jacking");
    in.pt_stress_mpa = 250.0;  // Unwedged live tension!
    in.mission_cmd = Rig5Mission::none;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && !o.pt_jack_extend_cmd && !o.homing_retract_cmd,
          "C-6/H-7: mid-mission abort under unwedged tension cuts extend and refuses unattended retract");
  }
  // 6. C-6(4) regression: owning robot leaving room mid-operation faults immediately
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.12;
    in.anchor_plate_seated = true;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.mset_in_room_zone = false;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::zone_mutex_conflict && !o.pt_jack_extend_cmd,
          "C-6: owning M-SET leaving room mid-jacking trips zone_mutex_conflict");
  }
  // 7. Overtension > 0.75 f_pu trips immediately in any state
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mset_in_room_zone = true;
    in.wall_alignment_err_mm = 0.15;
    in.anchor_plate_seated = true;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.pt_stress_mpa = 1450.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::pt_overtension_or_anchor_unseated &&
              !o.pt_jack_extend_cmd,
          "PT overtension > 0.75 f_pu trips safe_hold");
  }
  // 8. De-tensioning blocked without vault centering locked AND load-bearing
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::dry_disassembly_detension;
    in.mset_in_room_zone = true;
    in.pt_stress_mpa = 520.8;
    in.vault_centering_locked = true;
    in.vault_centering_load_bearing = false;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::detension_verify_centering && !o.pt_jack_detension_cmd,
          "detension verify waits without opening release");
    o = seq.step(in, 121.0);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::vault_centering_not_locked &&
              !o.pt_jack_detension_cmd,
          "unloaded vault centering faults vault_centering_not_locked");
  }
  // 9. Loss of vault centering mid-detension faults immediately + nominal detension completion
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::dry_disassembly_detension;
    in.mset_in_room_zone = true;
    in.pt_stress_mpa = 520.8;
    in.vault_centering_locked = true;
    in.vault_centering_load_bearing = true;
    seq.step(in, 0.1);
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::detension_release && o.pt_jack_detension_cmd, "detension active when centering loaded");
    in.vault_centering_load_bearing = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::vault_centering_not_locked &&
              !o.pt_jack_detension_cmd,
          "mid-detension centering drop cuts release immediately");
  }
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::dry_disassembly_detension;
    in.mset_in_room_zone = true;
    in.pt_stress_mpa = 520.8;
    in.vault_centering_locked = true;
    in.vault_centering_load_bearing = true;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.pt_stress_mpa = 4.0;
    in.pt_jack_retracted = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::complete && o.mission_complete && !o.pt_jack_detension_cmd,
          "completes safe PT detension when stress <= 10 MPa and jack retracted");
  }
}

void test_zone_mutex_and_live_mep_repair() {
  // 1. Concurrent M-SET + M-SERVE inside room zone faults immediately
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mset_in_room_zone = true;
    in.mserve_in_room_zone = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::zone_mutex_conflict &&
              !o.mset_motion_enable && !o.mserve_motion_enable,
          "concurrent M-SET + M-SERVE trips zone_mutex_conflict");
  }
  // 2. Entry guard rejects starting PT mission while M-SERVE is in room (zero 1-tick bypass)
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::pt_jack_and_lock;
    in.mserve_in_room_zone = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::zone_mutex_conflict &&
              !o.mset_motion_enable && !o.pt_jack_extend_cmd,
          "entry guard blocks PT mission when M-SERVE occupies room zone");
  }
  // 3. Entry guard rejects starting MEP repair while M-SET is in room (zero 1-tick bypass)
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::live_mep_repair;
    in.mset_in_room_zone = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::zone_mutex_conflict &&
              !o.mserve_motion_enable && !o.bay_shutter_open_cmd,
          "entry guard blocks MEP repair when M-SET occupies room zone");
  }
  // 4. C-6(1) regression: entry guard rejects fuse_swap_single when M-SET occupies room or M-SERVE absent
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::post_quake_fuse_swap;
    in.mset_in_room_zone = true;
    in.mserve_in_room_zone = false;
    in.pt_preload_verified = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::zone_mutex_conflict && !o.fuse_unbolt_enable,
          "C-6: fuse_swap_single blocks M-SET presence in room zone");
  }
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::post_quake_fuse_swap;
    in.mset_in_room_zone = false;
    in.mserve_in_room_zone = false;
    in.pt_preload_verified = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::zone_mutex_conflict && !o.fuse_unbolt_enable,
          "C-6: fuse_swap_single requires M-SERVE presence in room zone");
  }
  // 5. Nominal live MEP repair: prove-dead -> swap -> commission -> shutter closed BEFORE SSCB close
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::live_mep_repair;
    in.mserve_in_room_zone = true;
    in.bay_sscb_open = true;
    in.residual_bus_v = 48.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::mep_prove_dead && !o.bay_shutter_open_cmd, "holds prove_dead while 48 V present");
    in.residual_bus_v = 0.2;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::mep_swap_bay && o.bay_shutter_open_cmd && !o.bay_sscb_close_cmd,
          "opens bay shutter only after prove-dead <= 1.0 V");
    in.bay_swap_done = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::mep_commission_and_close && !o.bay_sscb_close_cmd,
          "SSCB close stays OFF before shutter_closed_confirmed");
    in.shutter_closed_confirmed = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::complete && o.bay_sscb_close_cmd && o.mission_complete,
          "SSCB close enabled ONLY after shutter closed and commissioning passes");
  }
  // 6. Sudden live voltage > 1.0 V during active bay swap trips immediately
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::live_mep_repair;
    in.mserve_in_room_zone = true;
    in.bay_sscb_open = true;
    in.residual_bus_v = 0.1;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.residual_bus_v = 12.0;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::live_bus_voltage && !o.bay_shutter_open_cmd,
          "live voltage spike mid-swap trips live_bus_voltage");
  }
  // 6b. R2-M1 regression: live 384 V bus while shutter is still open in mep_commission_and_close trips immediately
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::live_mep_repair;
    in.mserve_in_room_zone = true;
    in.bay_sscb_open = true;
    in.residual_bus_v = 0.1;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.bay_swap_done = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::mep_commission_and_close, "entered mep_commission_and_close");
    in.bay_sscb_open = false;
    in.residual_bus_v = 384.0;
    in.shutter_closed_confirmed = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::live_bus_voltage && !o.mserve_motion_enable,
          "R2-M1: live 384 V bus while bay shutter open in mep_commission_and_close trips live_bus_voltage");
  }
  // 7. Failed IR, zero SSCB trip time, or zero PE resistance blocks SSCB close even after shutter closes
  for (int mode = 0; mode < 3; ++mode) {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::live_mep_repair;
    in.mserve_in_room_zone = true;
    in.bay_sscb_open = true;
    in.residual_bus_v = 0.1;
    seq.step(in, 0.1);
    seq.step(in, 0.1);
    in.bay_swap_done = true;
    seq.step(in, 0.1);
    if (mode == 0) in.insulation_mohm = 40.0;
    if (mode == 1) in.sscb_trip_us = 0.0;
    if (mode == 2) in.pe_resistance_ohm = 0.0;
    in.shutter_closed_confirmed = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::commissioning_failed && !o.bay_sscb_close_cmd,
          "invalid IR/SSCB/PE commissioning blocks SSCB close");
  }
}

void test_single_fuse_swap_estop_nan_and_homing_reset() {
  // 1. Single-fuse rule: nominal completion & violation on 2 fuses or active drift
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::post_quake_fuse_swap;
    in.mserve_in_room_zone = true;
    in.active_drift_pct = 0.05;
    in.pt_preload_verified = true;
    in.unbolted_fuse_count = 1;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::fuse_swap_single && o.fuse_unbolt_enable, "allows 1-at-a-time fuse swap");
    in.unbolted_fuse_count = 0;
    in.replacement_fuse_torqued = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::complete && o.mission_complete && !o.fuse_unbolt_enable,
          "completes single fuse swap after torque verified");
  }
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::post_quake_fuse_swap;
    in.mserve_in_room_zone = true;
    in.active_drift_pct = 0.05;
    in.pt_preload_verified = true;
    in.unbolted_fuse_count = 2;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::fuse_swap_unsafe_state && !o.fuse_unbolt_enable,
          "entry guard blocks unbolting 2 fuses simultaneously");
  }
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.mission_cmd = Rig5Mission::post_quake_fuse_swap;
    in.mserve_in_room_zone = true;
    in.active_drift_pct = 0.40;
    in.pt_preload_verified = true;
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::fuse_swap_unsafe_state,
          "entry guard blocks fuse swap when active drift > 0.15%");
  }
  // 2. H-7 regression: stuck-high reset_cmd across E-stop release MUST NOT auto-reset; rising edge required
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    in.estop_clear = false;
    in.reset_cmd = true;  // Stuck high during E-stop!
    auto o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::estop_active, "E-stop latches safe_hold");

    in.estop_clear = true;
    in.pt_jack_retracted = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && !o.homing_retract_cmd,
          "H-7: held reset_cmd does NOT auto-reset safe_hold on E-stop release");

    // Release reset_cmd to false, then assert rising edge while fuse is unbolted (still blocked)
    in.reset_cmd = false;
    seq.step(in, 0.1);
    in.reset_cmd = true;
    in.unbolted_fuse_count = 1;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold, "reset refused while unbolted_fuse_count > 0");

    // Clear fuse count, release and press reset_cmd rising edge again -> enters homing safely
    in.unbolted_fuse_count = 0;
    in.reset_cmd = false;
    seq.step(in, 0.1);
    in.reset_cmd = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::homing && o.homing_retract_cmd, "rising-edge reset enters homing when safe");
    in.reset_cmd = false;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::homing, "stays in homing until jack retracted");
    in.pt_jack_retracted = true;
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::idle && o.fault == Rig5Fault::none, "returns to idle after safe homing");

    in.pt_stress_mpa = std::numeric_limits<double>::quiet_NaN();
    o = seq.step(in, 0.1);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::invalid_telemetry, "NaN telemetry latches safe_hold");
  }
  {
    Rig5RoomClosedLoopSequencer seq;
    Rig5Inputs in{};
    auto o = seq.step(in, 0.0);
    check(o.state == Rig5State::safe_hold && o.fault == Rig5Fault::invalid_telemetry, "zero dt_s faults invalid_telemetry");
  }
  // 3. Invalid config fails closed
  {
    Rig5Config bad{};
    bad.target_pt_stress_mpa = 1500.0;  // exceeds max_pt_jack_mpa
    Rig5RoomClosedLoopSequencer seq(bad);
    check(seq.state() == Rig5State::safe_hold && seq.fault() == Rig5Fault::invalid_telemetry,
          "invalid Rig5Config fails closed in ctor");
  }
}

}  // namespace

int main() {
  test_nominal_pt_jack_and_lock();
  test_pt_safety_interlocks_and_adversarial_bypasses();
  test_zone_mutex_and_live_mep_repair();
  test_single_fuse_swap_estop_nan_and_homing_reset();
  if (g_fails != 0) {
    std::cerr << "FAILED: acms_v2_rig5_room_closed_loop_tests (" << g_fails << "/" << g_checks << ")\n";
    return 1;
  }
  std::cout << "PASS: acms_v2_rig5_room_closed_loop_tests (" << g_checks << " checks)\n";
  return 0;
}

// SPDX-License-Identifier: Apache-2.0
// NON-SAFETY-RATED ACMS-V2 Rig 5 1:1 Closed-Loop Room & Unbonded PT Sequencer.
// Concept orchestration logic only; independent hardwired safety relays, PT jack
// pressure reliefs, bay LOTO disconnects, and zone light curtains are primary
// safeguards per ADR-0002. Zero physical validation performed.

#pragma once

#include <cmath>
#include <cstdint>

namespace acms_v2 {

enum class Rig5Mission : std::uint8_t {
  none = 0,
  pt_jack_and_lock = 1,
  live_mep_repair = 2,
  post_quake_fuse_swap = 3,
  dry_disassembly_detension = 4,
};

enum class Rig5State : std::uint8_t {
  idle = 0,
  homing = 1,
  pt_align_verify = 2,
  pt_jacking = 3,
  pt_wedge_lock = 4,
  mep_prove_dead = 5,
  mep_swap_bay = 6,
  mep_commission_and_close = 7,
  fuse_swap_single = 8,
  detension_verify_centering = 9,
  detension_release = 10,
  complete = 11,
  safe_hold = 12,
};

enum class Rig5Fault : std::uint8_t {
  none = 0,
  estop_active = 1,
  invalid_telemetry = 2,
  zone_mutex_conflict = 3,
  wall_alignment_out_of_spec = 4,
  pt_overtension_or_anchor_unseated = 5,
  vault_centering_not_locked = 6,
  live_bus_voltage = 7,
  commissioning_failed = 8,
  fuse_swap_unsafe_state = 9,
  stage_timeout = 10,
};

struct Rig5Config {
  double max_wall_align_mm = 0.50;
  double target_pt_stress_mpa = 520.8;    // 0.28 f_pu for 2.70 m wall / 2.90 m tendon
  double pt_stress_tol_mpa = 20.0;
  double max_pt_jack_mpa = 1395.0;        // 0.75 f_pu jacking hard ceiling
  double max_residual_bus_v = 1.0;
  double max_sscb_trip_us = 50.0;
  double min_insulation_mohm = 100.0;
  double max_pe_resistance_ohm = 0.10;
  double max_proof_drop_kpa = 1.0;
  double max_fuse_swap_drift_pct = 0.15;
  double stage_timeout_s = 120.0;
};

struct Rig5Inputs {
  bool estop_clear = true;
  bool reset_cmd = false;
  Rig5Mission mission_cmd = Rig5Mission::none;

  // Room-zone single-owner mutex telemetry
  bool mset_in_room_zone = false;
  bool mserve_in_room_zone = false;

  // Wall & unbonded PT jacking telemetry
  double wall_alignment_err_mm = 0.0;
  bool anchor_plate_seated = false;
  double pt_stress_mpa = 0.0;
  bool pt_wedge_locked = false;
  bool pt_jack_retracted = true;

  // Vault centering telemetry (mandatory prior to PT de-tensioning)
  bool vault_centering_locked = false;
  bool vault_centering_load_bearing = false;

  // Seismic fuse swap telemetry
  double active_drift_pct = 0.0;
  bool pt_preload_verified = false;
  std::uint32_t unbolted_fuse_count = 0;
  bool replacement_fuse_torqued = false;

  // Live-room MEP LOTO & commissioning telemetry
  bool bay_sscb_open = true;
  double residual_bus_v = 0.0;
  bool bay_swap_done = false;
  double sscb_trip_us = 25.0;
  double insulation_mohm = 500.0;
  double pe_resistance_ohm = 0.04;
  double proof_drop_kpa = 0.30;
  bool shutter_closed_confirmed = false;
};

struct Rig5Outputs {
  Rig5State state = Rig5State::idle;
  Rig5Fault fault = Rig5Fault::none;
  bool mset_motion_enable = false;
  bool mserve_motion_enable = false;
  bool pt_jack_extend_cmd = false;
  bool pt_jack_detension_cmd = false;
  bool bay_shutter_open_cmd = false;
  bool bay_sscb_close_cmd = false;
  bool fuse_unbolt_enable = false;
  bool homing_retract_cmd = false;
  bool mission_complete = false;
};

class Rig5RoomClosedLoopSequencer {
 public:
  explicit Rig5RoomClosedLoopSequencer(const Rig5Config& cfg = Rig5Config{}) : cfg_(cfg) {
    if (!is_valid_config(cfg_)) {
      state_ = Rig5State::safe_hold;
      fault_ = Rig5Fault::invalid_telemetry;
    }
  }

  Rig5State state() const { return state_; }
  Rig5Fault fault() const { return fault_; }

  Rig5Outputs step(const Rig5Inputs& in, double dt_s) {
    // Capture rising edge of reset_cmd on every tick so a stuck-high reset_cmd can never auto-reset.
    const bool reset_edge = in.reset_cmd && !prev_reset_cmd_;
    prev_reset_cmd_ = in.reset_cmd;

    if (!is_valid_config(cfg_)) {
      return trip(Rig5Fault::invalid_telemetry, in);
    }
    if (!in.estop_clear) {
      return trip(Rig5Fault::estop_active, in);
    }
    if (!is_valid_inputs(in, dt_s)) {
      return trip(Rig5Fault::invalid_telemetry, in);
    }
    // Global room-zone single-owner mutex across ALL states (including idle/homing).
    if (in.mset_in_room_zone && in.mserve_in_room_zone) {
      return trip(Rig5Fault::zone_mutex_conflict, in);
    }
    // Global PT overtension guard.
    if (in.pt_stress_mpa > cfg_.max_pt_jack_mpa) {
      return trip(Rig5Fault::pt_overtension_or_anchor_unseated, in);
    }

    if (state_ == Rig5State::safe_hold) {
      if (reset_edge && in.mission_cmd == Rig5Mission::none && in.unbolted_fuse_count == 0 &&
          safe_to_home(in)) {
        fault_ = Rig5Fault::none;
        active_mission_ = Rig5Mission::none;
        enter(Rig5State::homing);
      }
      return build_outputs(in);
    }

    if (state_ == Rig5State::complete) {
      if (in.mission_cmd == Rig5Mission::none) {
        active_mission_ = Rig5Mission::none;
        enter(Rig5State::idle);
      }
      return build_outputs(in);
    }

    if (state_ == Rig5State::homing) {
      if (!safe_to_home(in)) {
        return trip(Rig5Fault::pt_overtension_or_anchor_unseated, in);
      }
      if (in.pt_jack_retracted && !in.mset_in_room_zone && !in.mserve_in_room_zone) {
        enter(Rig5State::idle);
        return build_outputs(in);
      }
      if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
      return build_outputs(in);
    }

    // Mid-mission abort or invalid hot-switch check before any active-state actuation.
    if (state_ != Rig5State::idle) {
      if (in.mission_cmd == Rig5Mission::none) {
        active_mission_ = Rig5Mission::none;
        if (in.unbolted_fuse_count > 0) {
          return trip(Rig5Fault::fuse_swap_unsafe_state, in);
        }
        if (!safe_to_home(in)) {
          return trip(Rig5Fault::pt_overtension_or_anchor_unseated, in);
        }
        enter(Rig5State::homing);
        return build_outputs(in);
      }
      if (in.mission_cmd != active_mission_) {
        return trip(Rig5Fault::invalid_telemetry, in);
      }
    }

    // Current-state invariant check BEFORE actuation or transition.
    const Rig5Fault cur_f = check_state_invariants(state_, in);
    if (cur_f != Rig5Fault::none) {
      return trip(cur_f, in);
    }

    switch (state_) {
      case Rig5State::idle:
        if (in.mission_cmd == Rig5Mission::pt_jack_and_lock) {
          active_mission_ = in.mission_cmd;
          return try_enter(Rig5State::pt_align_verify, in);
        }
        if (in.mission_cmd == Rig5Mission::live_mep_repair) {
          active_mission_ = in.mission_cmd;
          return try_enter(Rig5State::mep_prove_dead, in);
        }
        if (in.mission_cmd == Rig5Mission::post_quake_fuse_swap) {
          active_mission_ = in.mission_cmd;
          return try_enter(Rig5State::fuse_swap_single, in);
        }
        if (in.mission_cmd == Rig5Mission::dry_disassembly_detension) {
          active_mission_ = in.mission_cmd;
          return try_enter(Rig5State::detension_verify_centering, in);
        }
        return build_outputs(in);

      case Rig5State::pt_align_verify:
        if (in.wall_alignment_err_mm > cfg_.max_wall_align_mm) {
          return trip(Rig5Fault::wall_alignment_out_of_spec, in);
        }
        if (in.anchor_plate_seated && in.mset_in_room_zone) {
          return try_enter(Rig5State::pt_jacking, in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig5State::pt_jacking:
        if (in.pt_stress_mpa > cfg_.target_pt_stress_mpa + cfg_.pt_stress_tol_mpa) {
          return trip(Rig5Fault::pt_overtension_or_anchor_unseated, in);
        }
        if (std::fabs(in.pt_stress_mpa - cfg_.target_pt_stress_mpa) <= cfg_.pt_stress_tol_mpa) {
          return try_enter(Rig5State::pt_wedge_lock, in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig5State::pt_wedge_lock:
        if (std::fabs(in.pt_stress_mpa - cfg_.target_pt_stress_mpa) > cfg_.pt_stress_tol_mpa) {
          return trip(Rig5Fault::pt_overtension_or_anchor_unseated, in);
        }
        if (in.pt_wedge_locked && in.pt_jack_retracted) {
          enter(Rig5State::complete);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig5State::mep_prove_dead:
        if (in.bay_sscb_open && in.residual_bus_v <= cfg_.max_residual_bus_v && in.mserve_in_room_zone) {
          return try_enter(Rig5State::mep_swap_bay, in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::live_bus_voltage, in);
        return build_outputs(in);

      case Rig5State::mep_swap_bay:
        if (in.bay_swap_done) {
          return try_enter(Rig5State::mep_commission_and_close, in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig5State::mep_commission_and_close: {
        const bool comm_ok = commissioning_ok(in);
        if (in.shutter_closed_confirmed) {
          if (!comm_ok) return trip(Rig5Fault::commissioning_failed, in);
          enter(Rig5State::complete);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::commissioning_failed, in);
        return build_outputs(in);
      }

      case Rig5State::fuse_swap_single:
        if (in.replacement_fuse_torqued && in.unbolted_fuse_count == 0) {
          enter(Rig5State::complete);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig5State::detension_verify_centering:
        if (in.vault_centering_locked && in.vault_centering_load_bearing && in.mset_in_room_zone) {
          return try_enter(Rig5State::detension_release, in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::vault_centering_not_locked, in);
        return build_outputs(in);

      case Rig5State::detension_release:
        if (in.pt_stress_mpa <= 10.0 && in.pt_jack_retracted) {
          enter(Rig5State::complete);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig5Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig5State::homing:
      case Rig5State::complete:
      case Rig5State::safe_hold:
        return build_outputs(in);
    }
    return build_outputs(in);
  }

 private:
  static bool finite_pos(double v) { return std::isfinite(v) && v > 0.0; }
  static bool finite_nonneg(double v) { return std::isfinite(v) && v >= 0.0; }

  static bool is_valid_mission(Rig5Mission m) {
    const auto v = static_cast<std::uint8_t>(m);
    return v <= static_cast<std::uint8_t>(Rig5Mission::dry_disassembly_detension);
  }

  static bool safe_to_home(const Rig5Inputs& in) {
    // Do not command unattended jack retraction while an unwedged strand is live-tensioned (> 10 MPa).
    return in.pt_jack_retracted || in.pt_wedge_locked || in.pt_stress_mpa <= 10.0;
  }

  static bool is_valid_config(const Rig5Config& c) {
    return finite_pos(c.max_wall_align_mm) && finite_pos(c.target_pt_stress_mpa) &&
           finite_pos(c.pt_stress_tol_mpa) && finite_pos(c.max_pt_jack_mpa) &&
           c.target_pt_stress_mpa > c.pt_stress_tol_mpa &&
           c.target_pt_stress_mpa + c.pt_stress_tol_mpa <= c.max_pt_jack_mpa &&
           finite_pos(c.max_residual_bus_v) && finite_pos(c.max_sscb_trip_us) &&
           finite_pos(c.min_insulation_mohm) && finite_pos(c.max_pe_resistance_ohm) &&
           finite_pos(c.max_proof_drop_kpa) && finite_pos(c.max_fuse_swap_drift_pct) &&
           finite_pos(c.stage_timeout_s);
  }

  static bool is_valid_inputs(const Rig5Inputs& in, double dt_s) {
    return is_valid_mission(in.mission_cmd) && finite_pos(dt_s) &&
           finite_nonneg(in.wall_alignment_err_mm) && finite_nonneg(in.pt_stress_mpa) &&
           finite_nonneg(in.active_drift_pct) && finite_nonneg(in.residual_bus_v) &&
           finite_nonneg(in.sscb_trip_us) && finite_nonneg(in.insulation_mohm) &&
           finite_nonneg(in.pe_resistance_ohm) && finite_nonneg(in.proof_drop_kpa);
  }

  bool commissioning_ok(const Rig5Inputs& in) const {
    return in.sscb_trip_us > 0.0 && in.sscb_trip_us <= cfg_.max_sscb_trip_us &&
           in.insulation_mohm >= cfg_.min_insulation_mohm &&
           in.pe_resistance_ohm > 0.0 && in.pe_resistance_ohm <= cfg_.max_pe_resistance_ohm &&
           in.proof_drop_kpa <= cfg_.max_proof_drop_kpa;
  }

  Rig5Fault check_state_invariants(Rig5State st, const Rig5Inputs& in) const {
    if (st == Rig5State::pt_align_verify || st == Rig5State::pt_jacking || st == Rig5State::pt_wedge_lock ||
        st == Rig5State::detension_verify_centering || st == Rig5State::detension_release) {
      if (in.mserve_in_room_zone) return Rig5Fault::zone_mutex_conflict;
    }
    if (st == Rig5State::pt_jacking || st == Rig5State::pt_wedge_lock || st == Rig5State::detension_release) {
      if (!in.mset_in_room_zone) return Rig5Fault::zone_mutex_conflict;
    }
    if (st == Rig5State::mep_prove_dead || st == Rig5State::mep_swap_bay ||
        st == Rig5State::mep_commission_and_close || st == Rig5State::fuse_swap_single) {
      if (in.mset_in_room_zone) return Rig5Fault::zone_mutex_conflict;
    }
    if (st == Rig5State::mep_swap_bay || st == Rig5State::mep_commission_and_close ||
        st == Rig5State::fuse_swap_single) {
      if (!in.mserve_in_room_zone) return Rig5Fault::zone_mutex_conflict;
    }
    if (st == Rig5State::pt_jacking || st == Rig5State::pt_wedge_lock) {
      if (in.wall_alignment_err_mm > cfg_.max_wall_align_mm) return Rig5Fault::wall_alignment_out_of_spec;
      if (!in.anchor_plate_seated) return Rig5Fault::pt_overtension_or_anchor_unseated;
      if (in.pt_stress_mpa > cfg_.target_pt_stress_mpa + cfg_.pt_stress_tol_mpa) {
        return Rig5Fault::pt_overtension_or_anchor_unseated;
      }
    }
    if (st == Rig5State::pt_wedge_lock) {
      if (std::fabs(in.pt_stress_mpa - cfg_.target_pt_stress_mpa) > cfg_.pt_stress_tol_mpa) {
        return Rig5Fault::pt_overtension_or_anchor_unseated;
      }
    }
    if (st == Rig5State::mep_swap_bay || (st == Rig5State::mep_commission_and_close && !in.shutter_closed_confirmed)) {
      if (!in.bay_sscb_open || in.residual_bus_v > cfg_.max_residual_bus_v) return Rig5Fault::live_bus_voltage;
    }
    if (st == Rig5State::fuse_swap_single) {
      if (in.active_drift_pct > cfg_.max_fuse_swap_drift_pct || !in.pt_preload_verified ||
          in.unbolted_fuse_count > 1) {
        return Rig5Fault::fuse_swap_unsafe_state;
      }
    }
    if (st == Rig5State::detension_release) {
      if (!in.vault_centering_locked || !in.vault_centering_load_bearing) {
        return Rig5Fault::vault_centering_not_locked;
      }
    }
    return Rig5Fault::none;
  }

  Rig5Outputs try_enter(Rig5State next, const Rig5Inputs& in) {
    const Rig5Fault f = check_state_invariants(next, in);
    if (f != Rig5Fault::none) return trip(f, in);
    enter(next);
    return build_outputs(in);
  }

  void enter(Rig5State next) {
    state_ = next;
    stage_elapsed_s_ = 0.0;
  }

  bool timed_out(double dt_s) {
    stage_elapsed_s_ += dt_s;
    return stage_elapsed_s_ >= cfg_.stage_timeout_s;
  }

  Rig5Outputs trip(Rig5Fault f, const Rig5Inputs& in) {
    state_ = Rig5State::safe_hold;
    fault_ = f;
    active_mission_ = Rig5Mission::none;
    stage_elapsed_s_ = 0.0;
    return build_outputs(in);
  }

  Rig5Outputs build_outputs(const Rig5Inputs& in) const {
    Rig5Outputs out{};
    out.state = state_;
    out.fault = fault_;
    if (state_ == Rig5State::safe_hold) {
      return out;
    }
    if (state_ == Rig5State::homing) {
      out.homing_retract_cmd = safe_to_home(in);
      return out;
    }
    if (state_ == Rig5State::complete) {
      out.mission_complete = true;
      if (active_mission_ == Rig5Mission::live_mep_repair && in.shutter_closed_confirmed && commissioning_ok(in)) {
        out.bay_sscb_close_cmd = true;
      }
      return out;
    }
    const bool mset_clear = !in.mserve_in_room_zone;
    const bool mserve_clear = !in.mset_in_room_zone;
    if (state_ == Rig5State::pt_align_verify && mset_clear) {
      out.mset_motion_enable = true;
    } else if (state_ == Rig5State::pt_jacking && mset_clear && in.mset_in_room_zone && in.anchor_plate_seated &&
               in.wall_alignment_err_mm <= cfg_.max_wall_align_mm &&
               in.pt_stress_mpa < cfg_.target_pt_stress_mpa - cfg_.pt_stress_tol_mpa) {
      out.mset_motion_enable = true;
      out.pt_jack_extend_cmd = true;
    } else if (state_ == Rig5State::pt_wedge_lock && mset_clear && in.mset_in_room_zone && in.anchor_plate_seated &&
               std::fabs(in.pt_stress_mpa - cfg_.target_pt_stress_mpa) <= cfg_.pt_stress_tol_mpa) {
      out.mset_motion_enable = true;
    } else if (state_ == Rig5State::mep_prove_dead && mserve_clear) {
      out.mserve_motion_enable = true;
    } else if (state_ == Rig5State::mep_swap_bay && mserve_clear && in.mserve_in_room_zone && in.bay_sscb_open &&
               in.residual_bus_v <= cfg_.max_residual_bus_v) {
      out.mserve_motion_enable = true;
      out.bay_shutter_open_cmd = true;
    } else if (state_ == Rig5State::mep_commission_and_close && mserve_clear && in.mserve_in_room_zone &&
               (in.shutter_closed_confirmed || (in.bay_sscb_open && in.residual_bus_v <= cfg_.max_residual_bus_v))) {
      out.mserve_motion_enable = true;
      if (in.shutter_closed_confirmed && commissioning_ok(in)) {
        out.bay_sscb_close_cmd = true;
      }
    } else if (state_ == Rig5State::fuse_swap_single && mserve_clear && in.mserve_in_room_zone &&
               in.active_drift_pct <= cfg_.max_fuse_swap_drift_pct &&
               in.pt_preload_verified && in.unbolted_fuse_count <= 1) {
      out.fuse_unbolt_enable = true;
      out.mserve_motion_enable = true;
    } else if (state_ == Rig5State::detension_verify_centering && mset_clear) {
      out.mset_motion_enable = true;
    } else if (state_ == Rig5State::detension_release && mset_clear && in.mset_in_room_zone &&
               in.vault_centering_locked && in.vault_centering_load_bearing) {
      out.mset_motion_enable = true;
      out.pt_jack_detension_cmd = true;
    }
    return out;
  }

  Rig5Config cfg_{};
  Rig5State state_ = Rig5State::idle;
  Rig5Fault fault_ = Rig5Fault::none;
  Rig5Mission active_mission_ = Rig5Mission::none;
  double stage_elapsed_s_ = 0.0;
  bool prev_reset_cmd_ = false;
};

}  // namespace acms_v2

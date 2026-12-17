// SPDX-License-Identifier: Apache-2.0
// NON-SAFETY-RATED ACMS-V2 Rig 0 M-EARTH Site-Variability & Foundation Sequencer.
// Concept orchestration logic only; independent hardwired 3-circuit spring brakes,
// statutory utility locate clearances, XRF radiation shutter interlocks, and IMU tilt
// relays are primary safeguards per ADR-0002. Zero physical validation performed.

#pragma once

#include <cmath>
#include <cstdint>

namespace acms_v2 {

enum class Rig0Mode : std::uint8_t {
  none = 0,
  gpr_utility_scan = 1,
  excavate_and_grade = 2,
  rock_breaker_fracture = 3,
  dewater_drawdown = 4,
  helical_pile_drive = 5,
  nir_xrf_assay = 6,
  plate_load_verify = 7,
};

enum class Rig0State : std::uint8_t {
  idle = 0,
  homing = 1,
  gpr_utility_scan = 2,
  excavate_and_grade = 3,
  rock_breaker_fracture = 4,
  dewater_drawdown = 5,
  helical_pile_drive = 6,
  nir_xrf_assay = 7,
  plate_load_verify = 8,
  site_handover_ready = 9,
  safe_hold = 10,
};

enum class Rig0Fault : std::uint8_t {
  none = 0,
  estop_active = 1,
  invalid_telemetry = 2,
  utility_exclusion_breach = 3,
  slope_rollover_limit = 4,
  xrf_radiation_interlock = 5,
  rock_strike_auger_overload = 6,
  dewater_pump_dry_or_overload = 7,
  bearing_or_dcp_failed = 8,
  stage_timeout = 9,
};

struct Rig0Config {
  double max_pitch_deg = 15.0;
  double max_roll_deg = 12.0;
  double min_utility_standoff_m = 0.50;
  double max_auger_torque_knm = 22.0;
  double max_hyd_pressure_mpa = 23.0;
  double max_pto_power_kw = 15.0;
  double max_toc_pct = 2.0;
  double max_sulfate_pct = 0.50;
  double min_plate_bearing_kpa = 150.0;
  double max_dcp_mm_per_blow = 15.0;
  double stage_timeout_s = 120.0;
};

struct Rig0Inputs {
  bool estop_clear = true;
  bool reset_cmd = false;
  Rig0Mode mode_cmd = Rig0Mode::none;

  // Slope & braking telemetry
  double pitch_deg = 2.0;
  double roll_deg = 2.0;
  bool implement_stowed = true;

  // Subsurface GPR/EM utility scan telemetry
  bool gpr_scan_complete = false;
  bool gpr_utility_clear = false;
  double min_utility_dist_m = 3.0;

  // Excavation, rock-breaker, dewatering & helical-pile telemetry
  double auger_torque_knm = 0.0;
  double hyd_pressure_mpa = 15.0;
  double pto_power_kw = 0.0;
  bool sump_water_present = true;
  bool piles_required = false;
  bool pile_torque_verified = false;
  bool rock_fractured_done = false;
  bool grade_done = false;
  bool dewater_target_reached = false;

  // Inline NIR/XRF assay telemetry
  bool hopper_lid_locked = true;
  bool xrf_source_energized = false;
  double toc_pct = 0.7;
  double sulfate_pct = 0.12;
  bool assay_sample_ready = false;

  // Ground-truth bearing handover telemetry
  double plate_bearing_kpa = 220.0;
  double dcp_mm_per_blow = 10.0;
  bool plate_test_complete = false;
};

struct Rig0Outputs {
  Rig0State state = Rig0State::idle;
  Rig0Fault fault = Rig0Fault::none;
  bool brakes_engaged = true;
  bool gpr_scan_enable = false;
  bool bucket_grade_enable = false;
  bool rock_breaker_enable = false;
  bool dewater_pump_enable = false;
  bool helical_auger_enable = false;
  bool xrf_assay_enable = false;
  bool feedstock_approved_cmd = false;
  bool spoil_reject_divert_cmd = false;
  bool plate_load_ram_enable = false;
  bool homing_stow_cmd = false;
  bool site_handover_ready = false;
};

class Rig0MEarthSiteSequencer {
 public:
  explicit Rig0MEarthSiteSequencer(const Rig0Config& cfg = Rig0Config{}) : cfg_(cfg) {
    if (!is_valid_config(cfg_)) {
      state_ = Rig0State::safe_hold;
      fault_ = Rig0Fault::invalid_telemetry;
    }
  }

  Rig0State state() const { return state_; }
  Rig0Fault fault() const { return fault_; }

  Rig0Outputs step(const Rig0Inputs& in, double dt_s) {
    const bool reset_edge = in.reset_cmd && !prev_reset_cmd_;
    prev_reset_cmd_ = in.reset_cmd;

    // XRF radiation shutter fault latches immediately and resists E-stop overwrite until lid locked & source off.
    if (xrf_hazard(in)) {
      xrf_interlock_latched_ = true;
    }

    if (!is_valid_config(cfg_)) {
      return trip(Rig0Fault::invalid_telemetry, in);
    }
    if (!in.estop_clear) {
      return trip(Rig0Fault::estop_active, in);
    }
    if (!is_valid_inputs(in, dt_s)) {
      return trip(Rig0Fault::invalid_telemetry, in);
    }
    if (xrf_hazard(in)) {
      return trip(Rig0Fault::xrf_radiation_interlock, in);
    }
    // Global cross-slope / pitch rollover guard across ALL states.
    if (in.pitch_deg > cfg_.max_pitch_deg || in.roll_deg > cfg_.max_roll_deg) {
      return trip(Rig0Fault::slope_rollover_limit, in);
    }

    if (state_ == Rig0State::safe_hold) {
      const bool xrf_ready_for_clear = !xrf_interlock_latched_ || (in.hopper_lid_locked && !in.xrf_source_energized);
      if (reset_edge && in.mode_cmd == Rig0Mode::none && !xrf_hazard(in) && xrf_ready_for_clear &&
          in.auger_torque_knm <= cfg_.max_auger_torque_knm && in.hyd_pressure_mpa <= cfg_.max_hyd_pressure_mpa &&
          in.pto_power_kw <= cfg_.max_pto_power_kw) {
        fault_ = Rig0Fault::none;
        xrf_interlock_latched_ = false;
        active_mode_ = Rig0Mode::none;
        enter(Rig0State::homing);
      }
      return build_outputs(in);
    }

    if (state_ == Rig0State::site_handover_ready) {
      if (in.mode_cmd == Rig0Mode::none) {
        active_mode_ = Rig0Mode::none;
        enter(Rig0State::idle);
      }
      return build_outputs(in);
    }

    if (state_ == Rig0State::homing) {
      if (in.implement_stowed && !in.xrf_source_energized) {
        enter(Rig0State::idle);
        return build_outputs(in);
      }
      if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
      return build_outputs(in);
    }

    // Mid-operation abort or invalid mode hot-switch guard.
    if (state_ != Rig0State::idle) {
      if (in.mode_cmd == Rig0Mode::none) {
        active_mode_ = Rig0Mode::none;
        enter(Rig0State::homing);
        return build_outputs(in);
      }
      if (in.mode_cmd != active_mode_) {
        return trip(Rig0Fault::invalid_telemetry, in);
      }
    }

    // Check current-state invariants BEFORE transition/actuation.
    const Rig0Fault cur_f = check_state_invariants(state_, in);
    if (cur_f != Rig0Fault::none) {
      return trip(cur_f, in);
    }

    switch (state_) {
      case Rig0State::idle:
        if (in.mode_cmd == Rig0Mode::gpr_utility_scan) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::gpr_utility_scan, in);
        }
        if (in.mode_cmd == Rig0Mode::excavate_and_grade) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::excavate_and_grade, in);
        }
        if (in.mode_cmd == Rig0Mode::rock_breaker_fracture) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::rock_breaker_fracture, in);
        }
        if (in.mode_cmd == Rig0Mode::dewater_drawdown) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::dewater_drawdown, in);
        }
        if (in.mode_cmd == Rig0Mode::helical_pile_drive) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::helical_pile_drive, in);
        }
        if (in.mode_cmd == Rig0Mode::nir_xrf_assay) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::nir_xrf_assay, in);
        }
        if (in.mode_cmd == Rig0Mode::plate_load_verify) {
          active_mode_ = in.mode_cmd;
          return try_enter(Rig0State::plate_load_verify, in);
        }
        return build_outputs(in);

      case Rig0State::gpr_utility_scan:
        if (in.min_utility_dist_m < cfg_.min_utility_standoff_m) {
          gpr_verified_ = false;
          return trip(Rig0Fault::utility_exclusion_breach, in);
        }
        if (in.gpr_scan_complete) {
          if (!in.gpr_utility_clear) {
            gpr_verified_ = false;
            return trip(Rig0Fault::utility_exclusion_breach, in);
          }
          gpr_verified_ = true;
          active_mode_ = Rig0Mode::none;
          enter(Rig0State::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::excavate_and_grade:
        if (in.grade_done) {
          active_mode_ = Rig0Mode::none;
          enter(Rig0State::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::rock_breaker_fracture:
        if (in.rock_fractured_done) {
          active_mode_ = Rig0Mode::none;
          enter(Rig0State::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::dewater_drawdown:
        if (in.dewater_target_reached) {
          active_mode_ = Rig0Mode::none;
          enter(Rig0State::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::helical_pile_drive:
        if (in.pile_torque_verified) {
          active_mode_ = Rig0Mode::none;
          enter(Rig0State::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::nir_xrf_assay:
        if (in.assay_sample_ready) {
          // Soil qualification result emitted deterministically via feedstock_approved_cmd / spoil_reject_divert_cmd.
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::plate_load_verify:
        if (in.plate_test_complete) {
          const bool bearing_ok = in.plate_bearing_kpa >= cfg_.min_plate_bearing_kpa &&
                                  in.dcp_mm_per_blow > 0.0 && in.dcp_mm_per_blow <= cfg_.max_dcp_mm_per_blow &&
                                  (!in.piles_required || in.pile_torque_verified);
          if (!bearing_ok) {
            return trip(Rig0Fault::bearing_or_dcp_failed, in);
          }
          enter(Rig0State::site_handover_ready);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(Rig0Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig0State::homing:
      case Rig0State::site_handover_ready:
      case Rig0State::safe_hold:
        return build_outputs(in);
    }
    return build_outputs(in);
  }

 private:
  static bool finite_pos(double v) { return std::isfinite(v) && v > 0.0; }
  static bool finite_nonneg(double v) { return std::isfinite(v) && v >= 0.0; }

  static bool is_valid_mode(Rig0Mode m) {
    return static_cast<std::uint8_t>(m) <= static_cast<std::uint8_t>(Rig0Mode::plate_load_verify);
  }

  static bool xrf_hazard(const Rig0Inputs& in) {
    return in.xrf_source_energized && !in.hopper_lid_locked;
  }

  static bool is_valid_config(const Rig0Config& c) {
    return finite_pos(c.max_pitch_deg) && c.max_pitch_deg <= 30.0 &&
           finite_pos(c.max_roll_deg) && c.max_roll_deg <= 25.0 &&
           finite_pos(c.min_utility_standoff_m) && finite_pos(c.max_auger_torque_knm) &&
           finite_pos(c.max_hyd_pressure_mpa) && finite_pos(c.max_pto_power_kw) &&
           finite_pos(c.max_toc_pct) && c.max_toc_pct <= 100.0 &&
           finite_pos(c.max_sulfate_pct) && c.max_sulfate_pct <= 100.0 &&
           finite_pos(c.min_plate_bearing_kpa) && finite_pos(c.max_dcp_mm_per_blow) &&
           finite_pos(c.stage_timeout_s);
  }

  static bool is_valid_inputs(const Rig0Inputs& in, double dt_s) {
    return is_valid_mode(in.mode_cmd) && finite_pos(dt_s) &&
           finite_nonneg(in.pitch_deg) && in.pitch_deg <= 90.0 &&
           finite_nonneg(in.roll_deg) && in.roll_deg <= 90.0 &&
           finite_nonneg(in.min_utility_dist_m) && finite_nonneg(in.auger_torque_knm) &&
           finite_nonneg(in.hyd_pressure_mpa) && finite_nonneg(in.pto_power_kw) &&
           finite_nonneg(in.toc_pct) && in.toc_pct <= 100.0 &&
           finite_nonneg(in.sulfate_pct) && in.sulfate_pct <= 100.0 &&
           finite_nonneg(in.plate_bearing_kpa) && finite_nonneg(in.dcp_mm_per_blow);
  }

  bool utility_safe(const Rig0Inputs& in) const {
    return gpr_verified_ && in.gpr_utility_clear && in.min_utility_dist_m >= cfg_.min_utility_standoff_m;
  }

  Rig0Fault check_state_invariants(Rig0State st, const Rig0Inputs& in) const {
    if (st == Rig0State::gpr_utility_scan) {
      if (in.min_utility_dist_m < cfg_.min_utility_standoff_m) return Rig0Fault::utility_exclusion_breach;
    }
    if (st == Rig0State::excavate_and_grade || st == Rig0State::rock_breaker_fracture ||
        st == Rig0State::dewater_drawdown || st == Rig0State::helical_pile_drive ||
        st == Rig0State::plate_load_verify) {
      if (!utility_safe(in)) return Rig0Fault::utility_exclusion_breach;
    }
    if (st == Rig0State::excavate_and_grade || st == Rig0State::rock_breaker_fracture ||
        st == Rig0State::plate_load_verify) {
      if (in.hyd_pressure_mpa > cfg_.max_hyd_pressure_mpa) return Rig0Fault::rock_strike_auger_overload;
    }
    if (st == Rig0State::helical_pile_drive) {
      if (in.auger_torque_knm > cfg_.max_auger_torque_knm || in.hyd_pressure_mpa > cfg_.max_hyd_pressure_mpa ||
          in.pto_power_kw > cfg_.max_pto_power_kw) {
        return Rig0Fault::rock_strike_auger_overload;
      }
    }
    if (st == Rig0State::dewater_drawdown) {
      if (!in.sump_water_present || in.pto_power_kw > cfg_.max_pto_power_kw) {
        return Rig0Fault::dewater_pump_dry_or_overload;
      }
    }
    if (st == Rig0State::nir_xrf_assay) {
      if (!in.hopper_lid_locked) return Rig0Fault::xrf_radiation_interlock;
    }
    return Rig0Fault::none;
  }

  Rig0Outputs try_enter(Rig0State next, const Rig0Inputs& in) {
    const Rig0Fault f = check_state_invariants(next, in);
    if (f != Rig0Fault::none) return trip(f, in);
    enter(next);
    return build_outputs(in);
  }

  void enter(Rig0State next) {
    state_ = next;
    stage_elapsed_s_ = 0.0;
  }

  bool timed_out(double dt_s) {
    stage_elapsed_s_ += dt_s;
    return stage_elapsed_s_ >= cfg_.stage_timeout_s;
  }

  Rig0Outputs trip(Rig0Fault f, const Rig0Inputs& in) {
    state_ = Rig0State::safe_hold;
    fault_ = f;
    active_mode_ = Rig0Mode::none;
    stage_elapsed_s_ = 0.0;
    if (f == Rig0Fault::utility_exclusion_breach) {
      gpr_verified_ = false;
    }
    if (f == Rig0Fault::xrf_radiation_interlock) {
      xrf_interlock_latched_ = true;
    }
    return build_outputs(in);
  }

  Rig0Outputs build_outputs(const Rig0Inputs& in) const {
    Rig0Outputs out{};
    out.state = state_;
    out.fault = fault_;
    out.brakes_engaged = true;  // Default fail-safe: 3-circuit spring brakes engaged!
    if (state_ == Rig0State::safe_hold || xrf_interlock_latched_) {
      return out;
    }
    if (state_ == Rig0State::homing) {
      out.homing_stow_cmd = true;
      return out;
    }
    if (state_ == Rig0State::site_handover_ready) {
      out.site_handover_ready = true;
      return out;
    }
    if (state_ == Rig0State::gpr_utility_scan && in.pitch_deg <= cfg_.max_pitch_deg &&
        in.roll_deg <= cfg_.max_roll_deg && in.min_utility_dist_m >= cfg_.min_utility_standoff_m) {
      out.brakes_engaged = false;
      out.gpr_scan_enable = true;
    } else if (state_ == Rig0State::excavate_and_grade && utility_safe(in) &&
               in.hyd_pressure_mpa <= cfg_.max_hyd_pressure_mpa) {
      out.brakes_engaged = false;
      out.bucket_grade_enable = true;
    } else if (state_ == Rig0State::rock_breaker_fracture && utility_safe(in) &&
               in.hyd_pressure_mpa <= cfg_.max_hyd_pressure_mpa) {
      out.rock_breaker_enable = true;  // Brakes stay engaged while breaking rock!
    } else if (state_ == Rig0State::dewater_drawdown && utility_safe(in) && in.sump_water_present &&
               in.pto_power_kw <= cfg_.max_pto_power_kw) {
      out.dewater_pump_enable = true;
    } else if (state_ == Rig0State::helical_pile_drive && utility_safe(in) &&
               in.auger_torque_knm <= cfg_.max_auger_torque_knm &&
               in.hyd_pressure_mpa <= cfg_.max_hyd_pressure_mpa &&
               in.pto_power_kw <= cfg_.max_pto_power_kw) {
      out.helical_auger_enable = true;
    } else if (state_ == Rig0State::nir_xrf_assay && in.hopper_lid_locked) {
      out.xrf_assay_enable = true;
      if (in.assay_sample_ready) {
        const bool ok = in.toc_pct <= cfg_.max_toc_pct && in.sulfate_pct <= cfg_.max_sulfate_pct;
        out.feedstock_approved_cmd = ok;
        out.spoil_reject_divert_cmd = !ok;
      }
    } else if (state_ == Rig0State::plate_load_verify && utility_safe(in) &&
               in.hyd_pressure_mpa <= cfg_.max_hyd_pressure_mpa) {
      out.plate_load_ram_enable = true;
    }
    return out;
  }

  Rig0Config cfg_{};
  Rig0State state_ = Rig0State::idle;
  Rig0Fault fault_ = Rig0Fault::none;
  Rig0Mode active_mode_ = Rig0Mode::none;
  double stage_elapsed_s_ = 0.0;
  bool prev_reset_cmd_ = false;
  bool gpr_verified_ = false;
  bool xrf_interlock_latched_ = false;
};

}  // namespace acms_v2

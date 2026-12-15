// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference for the ACMS-V2 Rig 3 M-SET
// open-web triangular truss and dual-tracker/AprilTag/F-T zero-operator placement bench.
// Hardwired dual-channel E-stop, perimeter light curtain, fail-safe Z-hoist brake,
// mechanical core-bore anti-drop latch, and independent anemometer relay remain the
// sole protective safeguards per ADR-0002. Zero MCU or physical I/O.
#ifndef OCE_ACMS_V2_RIG3_TRUSS_PLACEMENT_HPP
#define OCE_ACMS_V2_RIG3_TRUSS_PLACEMENT_HPP

#include <cmath>
#include <stdexcept>

namespace oce::acms_v2 {

enum class Rig3State {
  idle,
  homing,
  tracker_lock,
  pick_verify,
  transit,
  apriltag_approach,
  ft_impedance_seat,
  latch_release,
  retract,
  complete,
  wind_hold,
  fault
};

enum class Rig3Fault {
  none,
  estop,
  light_curtain_open,
  invalid_telemetry,
  dual_tracker_loss,
  tracker_divergence,
  gripper_latch_not_locked,
  pad_overstress,
  ft_overload,
  hoist_overload,
  wind_severe,
  climbing_pawl_open,
  stage_timeout
};

struct Rig3Config {
  double max_ft_lateral_n{250.0};
  double max_pad_stress_mpa{0.20};
  double max_hoist_load_kg{1000.0};
  double unloaded_release_kg{25.0};
  double max_operating_wind_mps{12.0};
  double wind_resume_hysteresis_mps{10.0};
  double severe_wind_fault_mps{20.0};
  double max_tracker_divergence_mm{1.50};
  double apriltag_handoff_mm{1.00};
  double seated_tol_mm{0.20};
  double seat_dwell_s{0.30};
  double stage_timeout_s{30.0};
};

// Every permissive defaults to the unsafe value so unwired inputs fail closed.
struct Rig3Inputs {
  bool estop_released{false};
  bool light_curtain_clear{false};
  bool climbing_pawls_locked{false};
  bool start_request{false};
  bool resume_request{false};
  bool reset_request{false};
  bool trolley_at_home{false};
  bool tracker_a_ok{false};
  bool tracker_b_ok{false};
  bool core_backup_latch_engaged{false};
  bool at_transit_target{false};
  bool apriltag_locked{false};
  bool block_contact_seated{false};
  bool gripper_released{false};
  bool head_retracted_clear{false};
  double tracker_divergence_mm{std::nan("")};
  double xy_error_mm{std::nan("")};
  double z_error_mm{std::nan("")};
  double ft_lateral_n{std::nan("")};
  double pad_contact_stress_mpa{std::nan("")};
  double hoist_load_kg{std::nan("")};
  double wind_speed_mps{std::nan("")};
};

struct Rig3Outputs {
  Rig3State state{Rig3State::fault};
  Rig3Fault fault{Rig3Fault::invalid_telemetry};
  bool trolley_drive_enable{false};
  bool z_servo_enable{false};
  bool reduced_speed_mode{false};
  bool degraded_single_tracker{false};
  bool hoist_brake_engage{true};
  bool anti_drop_latch_cmd{true};
  bool latch_release_cmd{false};
  bool trial_record_ready{false};
};

class Rig3PlacementController final {
 public:
  explicit Rig3PlacementController(Rig3Config cfg = {}) : cfg_(cfg) {
    if (!finite_pos(cfg_.max_ft_lateral_n) || !finite_pos(cfg_.max_pad_stress_mpa) ||
        !finite_pos(cfg_.max_hoist_load_kg) || !finite_pos(cfg_.unloaded_release_kg) ||
        !finite_pos(cfg_.max_operating_wind_mps) || !finite_pos(cfg_.wind_resume_hysteresis_mps) ||
        !finite_pos(cfg_.severe_wind_fault_mps) || !finite_pos(cfg_.max_tracker_divergence_mm) ||
        !finite_pos(cfg_.apriltag_handoff_mm) || !finite_pos(cfg_.seated_tol_mm) ||
        !finite_pos(cfg_.seat_dwell_s) || !finite_pos(cfg_.stage_timeout_s)) {
      throw std::invalid_argument("Rig3Config parameters must be finite and strictly positive");
    }
    if (cfg_.unloaded_release_kg >= cfg_.max_hoist_load_kg) {
      throw std::invalid_argument("unloaded_release_kg must be < max_hoist_load_kg");
    }
    if (cfg_.seat_dwell_s >= cfg_.stage_timeout_s) {
      throw std::invalid_argument("seat_dwell_s must be < stage_timeout_s");
    }
    if (cfg_.wind_resume_hysteresis_mps >= cfg_.max_operating_wind_mps ||
        cfg_.severe_wind_fault_mps <= cfg_.max_operating_wind_mps) {
      throw std::invalid_argument("wind thresholds must satisfy resume < operating < severe");
    }
  }

  Rig3State state() const noexcept { return state_; }
  Rig3Fault fault() const noexcept { return fault_; }
  Rig3State resume_state() const noexcept { return resume_state_; }

  Rig3Outputs step(const Rig3Inputs& in, double dt_s) noexcept {
    if (!std::isfinite(dt_s) || dt_s <= 0.0) {
      return trip(Rig3Fault::invalid_telemetry, in);
    }
    if (!in.estop_released) {
      return trip(Rig3Fault::estop, in);
    }
    if (!in.light_curtain_clear) {
      return trip(Rig3Fault::light_curtain_open, in);
    }
    if (!in.climbing_pawls_locked) {
      return trip(Rig3Fault::climbing_pawl_open, in);
    }
    if (!telemetry_valid(in)) {
      return trip(Rig3Fault::invalid_telemetry, in);
    }
    if (in.wind_speed_mps > cfg_.severe_wind_fault_mps) {
      return trip(Rig3Fault::wind_severe, in);
    }
    if (in.hoist_load_kg > cfg_.max_hoist_load_kg) {
      return trip(Rig3Fault::hoist_overload, in);
    }
    if (in.pad_contact_stress_mpa > cfg_.max_pad_stress_mpa) {
      return trip(Rig3Fault::pad_overstress, in);
    }
    if (in.ft_lateral_n > cfg_.max_ft_lateral_n) {
      return trip(Rig3Fault::ft_overload, in);
    }

    if (state_ == Rig3State::fault) {
      if (in.reset_request && !in.start_request) {
        state_ = Rig3State::idle;
        fault_ = Rig3Fault::none;
        stage_elapsed_s_ = 0.0;
        seat_dwell_elapsed_s_ = 0.0;
      }
      // Note: build_outputs ALWAYS retains anti_drop_latch_cmd while hoist_load_kg > unloaded_release_kg
      return build_outputs(in, false);
    }

    // Wind hold handling: monitor backup latch while waiting; on resume, FALL THROUGH into full checks!
    if (state_ == Rig3State::wind_hold) {
      if (is_loaded_stage(resume_state_) && !in.core_backup_latch_engaged) {
        return trip(Rig3Fault::gripper_latch_not_locked, in);
      }
      if (in.wind_speed_mps <= cfg_.wind_resume_hysteresis_mps && in.resume_request) {
        state_ = resume_state_;
        stage_elapsed_s_ = 0.0;
        seat_dwell_elapsed_s_ = 0.0;
        // Fall through to verify all optical, latch, and stage interlocks on the SAME tick!
      } else {
        return build_outputs(in, is_single_tracker(in));
      }
    }

    // Wind hold gate during active motion (or when attempting to start above operating wind)
    if (state_ != Rig3State::idle && state_ != Rig3State::complete &&
        in.wind_speed_mps > cfg_.max_operating_wind_mps) {
      resume_state_ = state_;
      state_ = Rig3State::wind_hold;
      stage_elapsed_s_ = 0.0;
      seat_dwell_elapsed_s_ = 0.0;
      return build_outputs(in, is_single_tracker(in));
    }

    // Re-check optical & latch invariants for the current state BEFORE advancing
    Rig3Fault pre_fault = check_state_invariants(state_, in);
    if (pre_fault != Rig3Fault::none) {
      return trip(pre_fault, in);
    }

    const bool single_tracker = is_single_tracker(in);

    switch (state_) {
      case Rig3State::idle:
        if (in.start_request) {
          if (in.wind_speed_mps > cfg_.max_operating_wind_mps) {
            resume_state_ = in.trolley_at_home ? Rig3State::tracker_lock : Rig3State::homing;
            state_ = Rig3State::wind_hold;
            stage_elapsed_s_ = 0.0;
            seat_dwell_elapsed_s_ = 0.0;
            return build_outputs(in, single_tracker);
          }
          const Rig3State next = in.trolley_at_home ? Rig3State::tracker_lock : Rig3State::homing;
          const Rig3Fault f = check_state_invariants(next, in);
          if (f != Rig3Fault::none) return trip(f, in);
          enter(next);
        }
        return build_outputs(in, single_tracker);

      case Rig3State::homing:
        if (in.trolley_at_home) {
          const Rig3Fault f = check_state_invariants(Rig3State::tracker_lock, in);
          if (f != Rig3Fault::none) return trip(f, in);
          enter(Rig3State::tracker_lock);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::tracker_lock:
        if ((in.tracker_a_ok || in.tracker_b_ok) &&
            (!in.tracker_a_ok || !in.tracker_b_ok || in.tracker_divergence_mm <= cfg_.max_tracker_divergence_mm)) {
          enter(Rig3State::pick_verify);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::pick_verify:
        if (in.core_backup_latch_engaged && in.hoist_load_kg > cfg_.unloaded_release_kg) {
          const Rig3Fault f = check_state_invariants(Rig3State::transit, in);
          if (f != Rig3Fault::none) return trip(f, in);
          enter(Rig3State::transit);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::transit:
        if (in.at_transit_target) {
          enter(Rig3State::apriltag_approach);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::apriltag_approach:
        if (in.apriltag_locked && in.xy_error_mm <= cfg_.apriltag_handoff_mm) {
          enter(Rig3State::ft_impedance_seat);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::ft_impedance_seat:
        if (in.block_contact_seated && in.xy_error_mm <= cfg_.seated_tol_mm &&
            in.z_error_mm <= cfg_.seated_tol_mm && in.hoist_load_kg <= cfg_.unloaded_release_kg) {
          seat_dwell_elapsed_s_ += dt_s;
          if (seat_dwell_elapsed_s_ >= cfg_.seat_dwell_s) {
            enter(Rig3State::latch_release);
            return build_outputs(in, single_tracker);
          }
        } else {
          seat_dwell_elapsed_s_ = 0.0;
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::latch_release:
        if (in.gripper_released) {
          const Rig3Fault f = check_state_invariants(Rig3State::retract, in);
          if (f != Rig3Fault::none) return trip(f, in);
          enter(Rig3State::retract);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::retract:
        if (in.head_retracted_clear) {
          enter(Rig3State::complete);
          return build_outputs(in, single_tracker);
        }
        if (timed_out(dt_s)) return trip(Rig3Fault::stage_timeout, in);
        return build_outputs(in, single_tracker);

      case Rig3State::complete:
        if (!in.start_request && in.reset_request) {
          enter(Rig3State::idle);
        }
        return build_outputs(in, single_tracker);

      case Rig3State::wind_hold:
      case Rig3State::fault:
        return build_outputs(in, false);
    }
    return trip(Rig3Fault::invalid_telemetry, in);
  }

 private:
  static bool finite_pos(double v) noexcept { return std::isfinite(v) && v > 0.0; }
  static bool finite_nonneg(double v) noexcept { return std::isfinite(v) && v >= 0.0; }

  static bool telemetry_valid(const Rig3Inputs& in) noexcept {
    return finite_nonneg(in.tracker_divergence_mm) && finite_nonneg(in.xy_error_mm) &&
           finite_nonneg(in.z_error_mm) && finite_nonneg(in.ft_lateral_n) &&
           finite_nonneg(in.pad_contact_stress_mpa) && finite_nonneg(in.hoist_load_kg) &&
           finite_nonneg(in.wind_speed_mps);
  }

  static bool is_single_tracker(const Rig3Inputs& in) noexcept {
    return (in.tracker_a_ok && !in.tracker_b_ok) || (!in.tracker_a_ok && in.tracker_b_ok);
  }

  static bool is_optical_stage(Rig3State s) noexcept {
    return s == Rig3State::tracker_lock || s == Rig3State::pick_verify ||
           s == Rig3State::transit || s == Rig3State::apriltag_approach ||
           s == Rig3State::ft_impedance_seat;
  }

  static bool is_loaded_stage(Rig3State s) noexcept {
    return s == Rig3State::transit || s == Rig3State::apriltag_approach ||
           s == Rig3State::ft_impedance_seat;
  }

  Rig3Fault check_state_invariants(Rig3State s, const Rig3Inputs& in) const noexcept {
    if (is_optical_stage(s)) {
      if (!in.tracker_a_ok && !in.tracker_b_ok) {
        return Rig3Fault::dual_tracker_loss;
      }
      if (in.tracker_a_ok && in.tracker_b_ok && in.tracker_divergence_mm > cfg_.max_tracker_divergence_mm) {
        return Rig3Fault::tracker_divergence;
      }
    }
    if (is_loaded_stage(s) && !in.core_backup_latch_engaged) {
      return Rig3Fault::gripper_latch_not_locked;
    }
    if (s == Rig3State::homing && (!in.head_retracted_clear || in.hoist_load_kg > cfg_.unloaded_release_kg)) {
      return Rig3Fault::gripper_latch_not_locked;
    }
    if (s == Rig3State::latch_release &&
        (in.hoist_load_kg > cfg_.unloaded_release_kg || !in.block_contact_seated)) {
      return Rig3Fault::gripper_latch_not_locked;
    }
    if (s == Rig3State::retract && (in.hoist_load_kg > cfg_.unloaded_release_kg || !in.gripper_released)) {
      return Rig3Fault::gripper_latch_not_locked;
    }
    return Rig3Fault::none;
  }

  void enter(Rig3State next) noexcept {
    state_ = next;
    stage_elapsed_s_ = 0.0;
    seat_dwell_elapsed_s_ = 0.0;
  }

  bool timed_out(double dt_s) noexcept {
    stage_elapsed_s_ += dt_s;
    return stage_elapsed_s_ > cfg_.stage_timeout_s;
  }

  Rig3Outputs trip(Rig3Fault f, const Rig3Inputs& in) noexcept {
    state_ = Rig3State::fault;
    fault_ = f;
    return build_outputs(in, false);
  }

  Rig3Outputs build_outputs(const Rig3Inputs& in, bool single_tracker) const noexcept {
    Rig3Outputs out{};
    out.state = state_;
    out.fault = fault_;
    out.degraded_single_tracker = single_tracker && (state_ != Rig3State::fault);
    out.reduced_speed_mode =
        out.degraded_single_tracker || (state_ == Rig3State::apriltag_approach) ||
        (state_ == Rig3State::ft_impedance_seat);

    const bool moving = (state_ == Rig3State::homing || state_ == Rig3State::transit ||
                         state_ == Rig3State::apriltag_approach || state_ == Rig3State::ft_impedance_seat ||
                         state_ == Rig3State::retract);
    out.trolley_drive_enable =
        (state_ == Rig3State::homing || state_ == Rig3State::transit ||
         state_ == Rig3State::apriltag_approach || state_ == Rig3State::ft_impedance_seat);
    out.z_servo_enable = moving;
    out.hoist_brake_engage = !moving;

    // NEVER drop anti-drop latch while a load (> unloaded_release_kg) or invalid telemetry is present!
    const bool load_present_or_unknown =
        !std::isfinite(in.hoist_load_kg) || (in.hoist_load_kg > cfg_.unloaded_release_kg);
    const bool safe_to_release =
        (state_ == Rig3State::latch_release) && !load_present_or_unknown && in.block_contact_seated;
    out.latch_release_cmd = safe_to_release;
    out.anti_drop_latch_cmd =
        load_present_or_unknown ||
        (state_ != Rig3State::latch_release && state_ != Rig3State::retract &&
         state_ != Rig3State::complete && state_ != Rig3State::idle);
    out.trial_record_ready = (state_ == Rig3State::complete);
    return out;
  }

  Rig3Config cfg_{};
  Rig3State state_{Rig3State::idle};
  Rig3State resume_state_{Rig3State::idle};
  Rig3Fault fault_{Rig3Fault::none};
  double stage_elapsed_s_{0.0};
  double seat_dwell_elapsed_s_{0.0};
};

}  // namespace oce::acms_v2

#endif

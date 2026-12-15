// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference for the ACMS-V2 Rig 2 / Rig 2B bench
// coupon press cycle (optional unloaded 5-deg wedge trim -> fill check -> pressure ramp ->
// dwell -> unload -> optional post-unload wall-release -> eject -> retract -> complete).
// Fault resets transition through PressState::homing -> PressState::idle without emitting
// a spurious record_ready flag. Hardwired E-stop/guard/light-curtain chains remain sole
// protective safeguards per ADR-0002. Zero MCU or physical I/O.
#ifndef OCE_ACMS_V2_RIG2_PRESS_CYCLE_HPP
#define OCE_ACMS_V2_RIG2_PRESS_CYCLE_HPP

#include <cmath>
#include <stdexcept>

namespace oce::acms_v2 {

enum class PressState {
  idle,
  wedge_position,
  ramp,
  dwell,
  unload,
  wall_release,
  eject,
  retract,
  homing,
  complete,
  fault
};

enum class PressFault {
  none,
  estop,
  guard_open,
  curtain_blocked,
  invalid_telemetry,
  overpressure,
  stroke_overtravel,
  ramp_stall,
  pressure_loss,
  wedge_under_load,
  wedge_jam,
  eject_force_exceeded,
  eject_stall,
  retract_stall
};

enum class BlockReason { none, permissive_missing, fill_depth_out_of_tolerance, fill_mass_out_of_tolerance };

struct PressConfig {
  double target_pressure_mpa{20.0};
  double ramp_rate_mpa_per_s{2.0};
  double dwell_s{5.0};
  double overpressure_fraction{1.05};
  double max_stroke_mm{55.0};
  double fill_depth_mm{195.0};
  double fill_depth_tol_mm{2.0};
  double fill_mass_kg{7.425};
  double fill_mass_tol_fraction{0.015};
  double unload_complete_mpa{0.5};
  double eject_travel_mm{165.0};
  double max_eject_force_kn{150.0};
  double eject_timeout_s{30.0};
  double retract_timeout_s{30.0};
  // Rig 2B split 5-deg self-locking wedge trim & post-unload wall-release options
  bool adjustable_wall_enabled{false};
  double wedge_trim_target_mm{0.0};        // [-15.0, +15.0] mm unloaded axial wedge trim
  double wedge_pos_tol_mm{0.05};
  double wedge_max_release_force_kn{40.0};
  double wedge_timeout_s{10.0};
};

// Every permissive defaults to the unsafe value so an unwired input fails closed.
struct PressInputs {
  bool estop_released{false};
  bool guard_closed{false};
  bool curtain_clear{false};
  bool start_request{false};
  bool reset_request{false};
  bool ram_home{false};
  double die_pressure_mpa{std::nan("")};
  double stroke_mm{std::nan("")};
  double fill_depth_mm{std::nan("")};
  double fill_mass_kg{std::nan("")};
  double eject_travel_mm{std::nan("")};
  double eject_force_kn{std::nan("")};
  // Rig 2B wedge feedback (validated whenever adjustable_wall_enabled is true)
  double wedge_pos_mm{std::nan("")};
  double wedge_release_force_kn{std::nan("")};
  bool wedge_released{false};
};

struct PressOutputs {
  PressState state{PressState::fault};
  PressFault fault{PressFault::invalid_telemetry};
  BlockReason blocked{BlockReason::permissive_missing};
  double pressure_setpoint_mpa{0.0};
  double wedge_position_cmd_mm{0.0};
  bool hydraulic_enable{false};
  bool dump_to_tank{true};
  bool ram_advance{false};
  bool ram_retract{false};
  bool eject_advance{false};
  bool wedge_trim_enable{false};
  bool wedge_release_enable{false};
  bool record_ready{false};
};

class PressCycleController final {
 public:
  explicit PressCycleController(PressConfig cfg = {}) : cfg_(cfg) {
    if (!std::isfinite(cfg_.target_pressure_mpa) || cfg_.target_pressure_mpa <= 0.0 ||
        cfg_.target_pressure_mpa > 25.0 || !std::isfinite(cfg_.ramp_rate_mpa_per_s) ||
        cfg_.ramp_rate_mpa_per_s <= 0.0 || cfg_.ramp_rate_mpa_per_s > 5.0 ||
        !std::isfinite(cfg_.dwell_s) || cfg_.dwell_s < 0.0 || !std::isfinite(cfg_.overpressure_fraction) ||
        cfg_.overpressure_fraction <= 1.0 || cfg_.overpressure_fraction > 1.10 ||
        !std::isfinite(cfg_.max_stroke_mm) || cfg_.max_stroke_mm <= 0.0 ||
        !std::isfinite(cfg_.fill_depth_mm) || cfg_.fill_depth_mm <= 0.0 ||
        !std::isfinite(cfg_.fill_depth_tol_mm) || cfg_.fill_depth_tol_mm <= 0.0 ||
        !std::isfinite(cfg_.fill_mass_kg) || cfg_.fill_mass_kg <= 0.0 ||
        !std::isfinite(cfg_.fill_mass_tol_fraction) || cfg_.fill_mass_tol_fraction <= 0.0 ||
        !std::isfinite(cfg_.unload_complete_mpa) || cfg_.unload_complete_mpa <= 0.0 ||
        cfg_.unload_complete_mpa >= cfg_.target_pressure_mpa ||
        !std::isfinite(cfg_.eject_travel_mm) || cfg_.eject_travel_mm <= 0.0 ||
        !std::isfinite(cfg_.max_eject_force_kn) || cfg_.max_eject_force_kn <= 0.0 ||
        !std::isfinite(cfg_.eject_timeout_s) || cfg_.eject_timeout_s <= 0.0 ||
        !std::isfinite(cfg_.retract_timeout_s) || cfg_.retract_timeout_s <= 0.0 ||
        !std::isfinite(cfg_.wedge_trim_target_mm) || std::fabs(cfg_.wedge_trim_target_mm) > 15.0 ||
        !std::isfinite(cfg_.wedge_pos_tol_mm) || cfg_.wedge_pos_tol_mm <= 0.0 ||
        !std::isfinite(cfg_.wedge_max_release_force_kn) || cfg_.wedge_max_release_force_kn <= 0.0 ||
        !std::isfinite(cfg_.wedge_timeout_s) || cfg_.wedge_timeout_s <= 0.0) {
      throw std::invalid_argument("invalid Rig 2 press cycle configuration");
    }
  }

  PressState state() const { return state_; }
  PressFault fault() const { return fault_; }

  PressOutputs step(const PressInputs& in, double dt_s) {
    if (!std::isfinite(dt_s) || dt_s <= 0.0 || dt_s > 0.5) {
      throw std::invalid_argument("dt_s must be in (0, 0.5]");
    }
    if (state_ != PressState::fault) {
      const PressFault violation = check_running_permissives(in);
      if (violation != PressFault::none) latch(violation);
    }
    switch (state_) {
      case PressState::fault:
        try_reset(in);
        break;
      case PressState::homing:
        step_homing(in, dt_s);
        break;
      case PressState::idle:
        try_start(in);
        break;
      case PressState::wedge_position:
        step_wedge_position(in, dt_s);
        break;
      case PressState::ramp:
        step_ramp(in, dt_s);
        break;
      case PressState::dwell:
        step_dwell(in, dt_s);
        break;
      case PressState::unload:
        step_unload(in, dt_s);
        break;
      case PressState::wall_release:
        step_wall_release(in, dt_s);
        break;
      case PressState::eject:
        step_eject(in, dt_s);
        break;
      case PressState::retract:
        step_retract(in, dt_s);
        break;
      case PressState::complete:
        if (!in.start_request) {
          state_ = PressState::idle;
          blocked_ = BlockReason::none;
        }
        break;
    }
    return outputs();
  }

 private:
  PressConfig cfg_;
  PressState state_{PressState::fault};
  PressFault fault_{PressFault::invalid_telemetry};
  BlockReason blocked_{BlockReason::permissive_missing};
  double setpoint_mpa_{0.0};
  double timer_s_{0.0};
  double low_pressure_s_{0.0};
  bool had_start_low_{false};

  static bool finite(double v) { return std::isfinite(v); }

  void latch(PressFault f) {
    state_ = PressState::fault;
    fault_ = f;
    setpoint_mpa_ = 0.0;
    timer_s_ = 0.0;
  }

  PressFault check_running_permissives(const PressInputs& in) const {
    if (!in.estop_released) return PressFault::estop;
    if (!in.guard_closed) return PressFault::guard_open;
    if (!in.curtain_clear) return PressFault::curtain_blocked;
    if (!finite(in.die_pressure_mpa) || in.die_pressure_mpa < -0.5 || !finite(in.stroke_mm)) {
      return PressFault::invalid_telemetry;
    }
    if (in.die_pressure_mpa > cfg_.target_pressure_mpa * cfg_.overpressure_fraction + 0.25) {
      return PressFault::overpressure;
    }
    return PressFault::none;
  }

  bool check_fill(const PressInputs& in) {
    if (!finite(in.fill_depth_mm) || !finite(in.fill_mass_kg)) {
      blocked_ = BlockReason::permissive_missing;
      return false;
    }
    if (std::fabs(in.fill_depth_mm - cfg_.fill_depth_mm) > cfg_.fill_depth_tol_mm) {
      blocked_ = BlockReason::fill_depth_out_of_tolerance;
      return false;
    }
    if (std::fabs(in.fill_mass_kg - cfg_.fill_mass_kg) > cfg_.fill_mass_kg * cfg_.fill_mass_tol_fraction) {
      blocked_ = BlockReason::fill_mass_out_of_tolerance;
      return false;
    }
    blocked_ = BlockReason::none;
    return true;
  }

  void try_start(const PressInputs& in) {
    if (!in.start_request) {
      had_start_low_ = true;
      blocked_ = BlockReason::none;
      return;
    }
    if (!had_start_low_) return;  // require a fresh rising edge after power-up or reset
    if (!in.ram_home) {
      blocked_ = BlockReason::permissive_missing;
      return;
    }
    if (cfg_.adjustable_wall_enabled) {
      // Rig 2B seats wedges on an empty unloaded cavity BEFORE fill verification.
      if (in.die_pressure_mpa > cfg_.unload_complete_mpa) {
        latch(PressFault::wedge_under_load);
        return;
      }
      blocked_ = BlockReason::none;
      had_start_low_ = false;
      setpoint_mpa_ = 0.0;
      timer_s_ = 0.0;
      state_ = PressState::wedge_position;
      return;
    }
    if (!check_fill(in)) return;
    had_start_low_ = false;
    setpoint_mpa_ = 0.0;
    timer_s_ = 0.0;
    state_ = PressState::ramp;
  }

  void step_wedge_position(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (in.die_pressure_mpa > cfg_.unload_complete_mpa) {
      latch(PressFault::wedge_under_load);
      return;
    }
    if (!finite(in.wedge_pos_mm)) {
      latch(PressFault::invalid_telemetry);
      return;
    }
    if (!in.wedge_released && std::fabs(in.wedge_pos_mm - cfg_.wedge_trim_target_mm) <= cfg_.wedge_pos_tol_mm) {
      if (check_fill(in)) {
        state_ = PressState::ramp;
        timer_s_ = 0.0;
        return;
      }
    }
    if (timer_s_ > cfg_.wedge_timeout_s) latch(PressFault::wedge_jam);
  }

  void step_ramp(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (cfg_.adjustable_wall_enabled && in.wedge_released) {
      latch(PressFault::wedge_under_load);
      return;
    }
    setpoint_mpa_ = std::fmin(cfg_.target_pressure_mpa, setpoint_mpa_ + cfg_.ramp_rate_mpa_per_s * dt);
    if (in.stroke_mm > cfg_.max_stroke_mm) {
      latch(PressFault::stroke_overtravel);
      return;
    }
    const double expected_s = cfg_.target_pressure_mpa / cfg_.ramp_rate_mpa_per_s;
    if (timer_s_ > 2.0 * expected_s + 5.0) {
      latch(PressFault::ramp_stall);
      return;
    }
    if (setpoint_mpa_ >= cfg_.target_pressure_mpa && in.die_pressure_mpa >= 0.98 * cfg_.target_pressure_mpa) {
      state_ = PressState::dwell;
      timer_s_ = 0.0;
      low_pressure_s_ = 0.0;
    }
  }

  void step_dwell(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (cfg_.adjustable_wall_enabled && in.wedge_released) {
      latch(PressFault::wedge_under_load);
      return;
    }
    if (in.stroke_mm > cfg_.max_stroke_mm) {
      latch(PressFault::stroke_overtravel);
      return;
    }
    if (in.die_pressure_mpa < 0.9 * cfg_.target_pressure_mpa) {
      low_pressure_s_ += dt;
      if (low_pressure_s_ > 1.0) {
        latch(PressFault::pressure_loss);
        return;
      }
    } else {
      low_pressure_s_ = 0.0;
    }
    if (timer_s_ >= cfg_.dwell_s) {
      state_ = PressState::unload;
      timer_s_ = 0.0;
    }
  }

  void step_unload(const PressInputs& in, double dt) {
    timer_s_ += dt;
    setpoint_mpa_ = std::fmax(0.0, setpoint_mpa_ - 2.0 * cfg_.ramp_rate_mpa_per_s * dt);
    if (in.die_pressure_mpa <= cfg_.unload_complete_mpa && setpoint_mpa_ <= 0.0) {
      state_ = cfg_.adjustable_wall_enabled ? PressState::wall_release : PressState::eject;
      timer_s_ = 0.0;
    } else if (timer_s_ > cfg_.target_pressure_mpa / cfg_.ramp_rate_mpa_per_s + 10.0) {
      latch(PressFault::ramp_stall);
    }
  }

  void step_wall_release(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (in.die_pressure_mpa > cfg_.unload_complete_mpa) {
      latch(PressFault::wedge_under_load);
      return;
    }
    if (!finite(in.wedge_release_force_kn) || in.wedge_release_force_kn < 0.0) {
      latch(PressFault::invalid_telemetry);
      return;
    }
    if (in.wedge_release_force_kn > cfg_.wedge_max_release_force_kn) {
      latch(PressFault::wedge_jam);
      return;
    }
    if (in.wedge_released) {
      state_ = PressState::eject;
      timer_s_ = 0.0;
      return;
    }
    if (timer_s_ > cfg_.wedge_timeout_s) latch(PressFault::wedge_jam);
  }

  void step_eject(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (!finite(in.eject_travel_mm) || !finite(in.eject_force_kn) || in.eject_force_kn < 0.0) {
      latch(PressFault::invalid_telemetry);
      return;
    }
    if (in.eject_force_kn > cfg_.max_eject_force_kn) {
      latch(PressFault::eject_force_exceeded);
      return;
    }
    if (in.eject_travel_mm >= cfg_.eject_travel_mm) {
      state_ = PressState::retract;
      timer_s_ = 0.0;
      return;
    }
    if (timer_s_ > cfg_.eject_timeout_s) latch(PressFault::eject_stall);
  }

  void step_retract(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (in.ram_home) {
      state_ = PressState::complete;
      timer_s_ = 0.0;
      return;
    }
    if (timer_s_ > cfg_.retract_timeout_s) latch(PressFault::retract_stall);
  }

  void step_homing(const PressInputs& in, double dt) {
    timer_s_ += dt;
    if (in.ram_home) {
      // Fault-recovery homing transitions directly to idle — NEVER sets record_ready.
      state_ = PressState::idle;
      blocked_ = BlockReason::none;
      timer_s_ = 0.0;
      had_start_low_ = false;
      return;
    }
    if (timer_s_ > cfg_.retract_timeout_s) latch(PressFault::retract_stall);
  }

  void try_reset(const PressInputs& in) {
    if (!in.reset_request || in.start_request) return;
    if (check_running_permissives(in) != PressFault::none) return;
    if (in.die_pressure_mpa > cfg_.unload_complete_mpa) return;
    state_ = PressState::homing;  // return the ram home before idle, without logging a cycle record
    fault_ = PressFault::none;
    timer_s_ = 0.0;
    had_start_low_ = false;
  }

  PressOutputs outputs() const {
    PressOutputs out;
    out.state = state_;
    out.fault = state_ == PressState::fault ? fault_ : PressFault::none;
    out.blocked = blocked_;
    out.pressure_setpoint_mpa = setpoint_mpa_;
    out.wedge_position_cmd_mm = cfg_.adjustable_wall_enabled ? cfg_.wedge_trim_target_mm : 0.0;
    const bool pressing = state_ == PressState::ramp || state_ == PressState::dwell || state_ == PressState::unload;
    out.hydraulic_enable = pressing || state_ == PressState::wall_release || state_ == PressState::eject ||
                           state_ == PressState::retract || state_ == PressState::homing;
    out.dump_to_tank = state_ == PressState::fault || state_ == PressState::idle ||
                       state_ == PressState::wedge_position || state_ == PressState::complete;
    out.ram_advance = state_ == PressState::ramp || state_ == PressState::dwell;
    out.eject_advance = state_ == PressState::eject;
    out.ram_retract = state_ == PressState::retract || state_ == PressState::homing;
    out.wedge_trim_enable = state_ == PressState::wedge_position;
    out.wedge_release_enable = state_ == PressState::wall_release;
    out.record_ready = state_ == PressState::complete;
    return out;
  }
};

}  // namespace oce::acms_v2

#endif  // OCE_ACMS_V2_RIG2_PRESS_CYCLE_HPP

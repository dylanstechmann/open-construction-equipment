// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference for the ACMS-V2 Rig 1 MANIFOLD-6S
// 1,000-cycle automated blind-mate endurance test bench sequencer.
// Hardwired E-stop, enclosure door, 500 V DC hipot interlock, and hydronic relief valves
// remain the sole protective safeguards per ADR-0002. Zero MCU or physical I/O.
#ifndef OCE_ACMS_V2_RIG1_BLIND_MATE_BENCH_HPP
#define OCE_ACMS_V2_RIG1_BLIND_MATE_BENCH_HPP

#include <cmath>
#include <stdexcept>

namespace oce::acms_v2 {

enum class Rig1State {
  idle,
  stage_offset,
  approach_cone,
  cam_latch,
  electrical_verify,
  proof_pressure,
  air_leak_test,
  pilot_unmate_sscb,
  retract_weigh,
  homing,
  complete,
  fault
};

enum class Rig1Fault {
  none,
  estop,
  enclosure_open,
  hipot_interlock_open,
  drip_pan_overflow,
  invalid_telemetry,
  axial_force_exceeded,
  cam_force_exceeded,
  sequence_pe_violation,
  sscb_trip_too_slow,
  insulation_low,
  proof_overpressure,
  stage_timeout
};

struct Rig1Config {
  double max_axial_force_n{120.0};
  double max_cam_force_n{120.0};
  double max_proof_pressure_kpa{950.0};
  double proof_target_kpa{900.0};
  double proof_hold_s{2.0};
  double air_test_pa{500.0};
  double air_hold_s{1.0};
  double electrical_dwell_s{0.25};
  double max_sscb_trip_us{100.0};
  double max_pe_resistance_ohm{0.10};
  double min_insulation_mohm{100.0};
  double stage_timeout_s{15.0};
  double target_dx_mm{0.0};
  double target_dy_mm{0.0};
  double target_dyaw_deg{0.0};
};

// Every permissive defaults to the unsafe value so unwired inputs fail closed.
struct Rig1Inputs {
  bool estop_released{false};
  bool enclosure_closed{false};
  bool hipot_interlock_closed{false};
  bool drip_pan_ok{false};
  bool start_request{false};
  bool reset_request{false};
  bool stage_at_home{false};
  bool stage_at_offset{false};
  bool cone_seated{false};
  bool cam_locked{false};
  bool pe_ground_made{false};
  bool power_blades_made{false};
  bool pilot_made{false};
  bool spill_weigh_complete{false};
  double axial_force_n{std::nan("")};
  double cam_force_n{std::nan("")};
  double hydronic_pressure_kpa{std::nan("")};
  double air_pressure_pa{std::nan("")};
  double pe_resistance_ohm{std::nan("")};
  double sscb_trip_us{std::nan("")};
  double insulation_mohm{std::nan("")};
};

struct Rig1Outputs {
  Rig1State state{Rig1State::fault};
  Rig1Fault fault{Rig1Fault::invalid_telemetry};
  bool stage_drive_enable{false};
  bool cam_actuator_enable{false};
  bool hydronic_proof_pump_enable{false};
  bool hydronic_bleed_open{true};
  bool air_blower_enable{false};
  bool sscb_close_cmd{false};
  bool hipot_500v_enable{false};
  bool retract_to_home{false};
  bool record_ready{false};
};

class Rig1BenchController final {
 public:
  static double max_corner_cone_error_mm(double dx_mm, double dy_mm, double dyaw_deg) {
    constexpr double kPi = 3.14159265358979323846;
    const double psi = dyaw_deg * kPi / 180.0;
    const double c = std::cos(psi);
    const double s = std::sin(psi);
    constexpr double kCones[4][2] = {{-154.0, -94.0}, {154.0, -94.0}, {-154.0, 94.0}, {154.0, 94.0}};
    double worst = 0.0;
    for (const auto& pt : kCones) {
      const double ex = dx_mm + pt[0] * (c - 1.0) - pt[1] * s;
      const double ey = dy_mm + pt[0] * s + pt[1] * (c - 1.0);
      const double err = std::hypot(ex, ey);
      if (err > worst) worst = err;
    }
    return worst;
  }

  explicit Rig1BenchController(Rig1Config cfg = {}) : cfg_(cfg) {
    if (!std::isfinite(cfg_.max_axial_force_n) || cfg_.max_axial_force_n <= 0.0 ||
        !std::isfinite(cfg_.max_cam_force_n) || cfg_.max_cam_force_n <= 0.0 ||
        !std::isfinite(cfg_.max_proof_pressure_kpa) || cfg_.max_proof_pressure_kpa <= 0.0 ||
        !std::isfinite(cfg_.proof_target_kpa) || cfg_.proof_target_kpa <= 0.0 ||
        cfg_.proof_target_kpa >= cfg_.max_proof_pressure_kpa ||
        !std::isfinite(cfg_.proof_hold_s) || cfg_.proof_hold_s <= 0.0 ||
        !std::isfinite(cfg_.air_test_pa) || cfg_.air_test_pa <= 0.0 ||
        !std::isfinite(cfg_.air_hold_s) || cfg_.air_hold_s <= 0.0 ||
        !std::isfinite(cfg_.electrical_dwell_s) || cfg_.electrical_dwell_s <= 0.0 ||
        !std::isfinite(cfg_.max_sscb_trip_us) || cfg_.max_sscb_trip_us <= 0.0 ||
        !std::isfinite(cfg_.max_pe_resistance_ohm) || cfg_.max_pe_resistance_ohm <= 0.0 ||
        !std::isfinite(cfg_.min_insulation_mohm) || cfg_.min_insulation_mohm <= 0.0 ||
        !std::isfinite(cfg_.stage_timeout_s) || cfg_.stage_timeout_s <= 0.0 ||
        !std::isfinite(cfg_.target_dx_mm) || std::fabs(cfg_.target_dx_mm) > 10.0 ||
        !std::isfinite(cfg_.target_dy_mm) || std::fabs(cfg_.target_dy_mm) > 10.0 ||
        !std::isfinite(cfg_.target_dyaw_deg) || std::fabs(cfg_.target_dyaw_deg) > 2.0 ||
        max_corner_cone_error_mm(cfg_.target_dx_mm, cfg_.target_dy_mm, cfg_.target_dyaw_deg) > 11.0) {
      throw std::invalid_argument("invalid Rig 1 bench configuration");
    }
  }

  Rig1State state() const { return state_; }
  Rig1Fault fault() const { return fault_; }

  Rig1Outputs step(const Rig1Inputs& in, double dt_s) {
    if (!std::isfinite(dt_s) || dt_s <= 0.0 || dt_s > 0.5) {
      throw std::invalid_argument("dt_s must be in (0, 0.5]");
    }
    if (state_ != Rig1State::fault) {
      const Rig1Fault violation = check_safety(in);
      if (violation != Rig1Fault::none) latch(violation);
    }
    switch (state_) {
      case Rig1State::fault:
        try_reset(in);
        break;
      case Rig1State::homing:
        timer_s_ += dt_s;
        // Never retract Z stage while cam is locked; unlatch first, then retract home.
        if (!in.cam_locked && in.stage_at_home) {
          state_ = Rig1State::idle;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
          had_start_low_ = false;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::idle:
        if (!in.start_request) {
          had_start_low_ = true;
        } else if (had_start_low_ && in.stage_at_home && !in.cam_locked) {
          had_start_low_ = false;
          state_ = Rig1State::stage_offset;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        }
        break;
      case Rig1State::stage_offset:
        timer_s_ += dt_s;
        if (in.stage_at_offset) {
          state_ = Rig1State::approach_cone;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::approach_cone:
        timer_s_ += dt_s;
        if (in.cone_seated && in.pe_ground_made) {
          state_ = Rig1State::cam_latch;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::cam_latch:
        timer_s_ += dt_s;
        if (in.cam_locked && in.pe_ground_made && in.power_blades_made && in.pilot_made) {
          if (!in.hipot_interlock_closed) {
            latch(Rig1Fault::hipot_interlock_open);
            break;
          }
          state_ = Rig1State::electrical_verify;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::electrical_verify:
        timer_s_ += dt_s;
        if (!in.hipot_interlock_closed) {
          latch(Rig1Fault::hipot_interlock_open);
          break;
        }
        if (!finite(in.pe_resistance_ohm) || in.pe_resistance_ohm < 0.0 ||
            !finite(in.insulation_mohm) || in.insulation_mohm < 0.0) {
          latch(Rig1Fault::invalid_telemetry);
          break;
        }
        if (in.pe_resistance_ohm >= cfg_.max_pe_resistance_ohm) {
          latch(Rig1Fault::sequence_pe_violation);
          break;
        }
        if (in.insulation_mohm < cfg_.min_insulation_mohm) {
          latch(Rig1Fault::insulation_low);
          break;
        }
        hold_s_ += dt_s;
        if (hold_s_ >= cfg_.electrical_dwell_s) {
          state_ = Rig1State::proof_pressure;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::proof_pressure:
        timer_s_ += dt_s;
        if (in.hydronic_pressure_kpa >= 0.98 * cfg_.proof_target_kpa) {
          hold_s_ += dt_s;
        } else {
          hold_s_ = 0.0;
        }
        if (hold_s_ >= cfg_.proof_hold_s) {
          state_ = Rig1State::air_leak_test;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::air_leak_test:
        timer_s_ += dt_s;
        if (!finite(in.air_pressure_pa)) {
          latch(Rig1Fault::invalid_telemetry);
          break;
        }
        if (std::fabs(in.air_pressure_pa) >= 0.95 * cfg_.air_test_pa) {
          hold_s_ += dt_s;
        } else {
          hold_s_ = 0.0;
        }
        if (hold_s_ >= cfg_.air_hold_s) {
          state_ = Rig1State::pilot_unmate_sscb;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::pilot_unmate_sscb:
        timer_s_ += dt_s;
        if (!in.pilot_made) {
          if (!finite(in.sscb_trip_us) || in.sscb_trip_us < 0.0) {
            latch(Rig1Fault::invalid_telemetry);
            break;
          }
          if (in.sscb_trip_us >= cfg_.max_sscb_trip_us) {
            latch(Rig1Fault::sscb_trip_too_slow);
            break;
          }
          if (!in.cam_locked) {
            state_ = Rig1State::retract_weigh;
            timer_s_ = 0.0;
            hold_s_ = 0.0;
            break;
          }
        }
        if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::retract_weigh:
        timer_s_ += dt_s;
        if (in.stage_at_home && in.spill_weigh_complete) {
          state_ = Rig1State::complete;
          timer_s_ = 0.0;
          hold_s_ = 0.0;
        } else if (timer_s_ > cfg_.stage_timeout_s) {
          latch(Rig1Fault::stage_timeout);
        }
        break;
      case Rig1State::complete:
        if (!in.start_request) state_ = Rig1State::idle;
        break;
    }
    return outputs(in);
  }

 private:
  Rig1Config cfg_;
  Rig1State state_{Rig1State::fault};
  Rig1Fault fault_{Rig1Fault::invalid_telemetry};
  double timer_s_{0.0};
  double hold_s_{0.0};
  bool had_start_low_{false};

  static bool finite(double v) { return std::isfinite(v); }

  void latch(Rig1Fault f) {
    state_ = Rig1State::fault;
    fault_ = f;
    timer_s_ = 0.0;
    hold_s_ = 0.0;
  }

  Rig1Fault check_safety(const Rig1Inputs& in) const {
    if (!in.estop_released) return Rig1Fault::estop;
    if (!in.enclosure_closed) return Rig1Fault::enclosure_open;
    if (!in.drip_pan_ok) return Rig1Fault::drip_pan_overflow;
    // PE ground must make first and break last across every active state.
    if ((in.power_blades_made || in.pilot_made) && !in.pe_ground_made) {
      return Rig1Fault::sequence_pe_violation;
    }
    if (!finite(in.axial_force_n) || in.axial_force_n < 0.0 ||
        !finite(in.cam_force_n) || in.cam_force_n < 0.0 ||
        !finite(in.hydronic_pressure_kpa) || in.hydronic_pressure_kpa < -5.0) {
      return Rig1Fault::invalid_telemetry;
    }
    if (in.axial_force_n > cfg_.max_axial_force_n) return Rig1Fault::axial_force_exceeded;
    if (in.cam_force_n > cfg_.max_cam_force_n) return Rig1Fault::cam_force_exceeded;
    if (in.hydronic_pressure_kpa > cfg_.max_proof_pressure_kpa) return Rig1Fault::proof_overpressure;
    return Rig1Fault::none;
  }

  void try_reset(const Rig1Inputs& in) {
    if (!in.reset_request || in.start_request) return;
    if (check_safety(in) != Rig1Fault::none) return;
    if (in.hydronic_pressure_kpa > 20.0) return;  // require depressurized manifold before reset
    state_ = Rig1State::homing;
    fault_ = Rig1Fault::none;
    timer_s_ = 0.0;
    hold_s_ = 0.0;
    had_start_low_ = false;
  }

  Rig1Outputs outputs(const Rig1Inputs& in) const {
    Rig1Outputs out;
    out.state = state_;
    out.fault = state_ == Rig1State::fault ? fault_ : Rig1Fault::none;
    const bool homing_unlatch = state_ == Rig1State::homing && in.cam_locked;
    const bool homing_retract = state_ == Rig1State::homing && !in.cam_locked;
    out.stage_drive_enable = state_ == Rig1State::stage_offset || state_ == Rig1State::approach_cone ||
                             state_ == Rig1State::retract_weigh || homing_retract;
    out.cam_actuator_enable =
        state_ == Rig1State::cam_latch || state_ == Rig1State::pilot_unmate_sscb || homing_unlatch;
    out.hydronic_proof_pump_enable = state_ == Rig1State::proof_pressure;
    out.hydronic_bleed_open = state_ == Rig1State::fault || state_ == Rig1State::homing ||
                              state_ == Rig1State::idle || state_ == Rig1State::retract_weigh ||
                              state_ == Rig1State::complete;
    out.air_blower_enable = state_ == Rig1State::air_leak_test;
    // SSCB closed strictly for the hot-unmate pilot-break verification window, never during wet proof.
    out.sscb_close_cmd = state_ == Rig1State::pilot_unmate_sscb && in.pilot_made;
    // Never assert 500 V DC hipot enable unless the enclosure/hipot interlock is verified closed.
    out.hipot_500v_enable = state_ == Rig1State::electrical_verify && in.hipot_interlock_closed;
    out.retract_to_home = state_ == Rig1State::retract_weigh || homing_retract;
    out.record_ready = state_ == Rig1State::complete;
    return out;
  }
};

}  // namespace oce::acms_v2

#endif  // OCE_ACMS_V2_RIG1_BLIND_MATE_BENCH_HPP

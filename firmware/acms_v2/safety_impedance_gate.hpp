// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference for ACMS-V2 dual-layer
// SF0/SF1 force-impedance and CY-23 signed-envelope control. Zero MCU or physical I/O.
#ifndef OCE_ACMS_V2_SAFETY_IMPEDANCE_GATE_HPP
#define OCE_ACMS_V2_SAFETY_IMPEDANCE_GATE_HPP

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace oce::acms_v2 {

enum class GateState { disabled, armed, stopped, fault };

enum class GateReason {
  disabled,
  armed,
  ok,
  sf0_estop,
  sf0_brake_redundancy_lost,
  sf0_shutter_interlock_open,
  sf0_loto_not_proven_dead,
  cy23_bad_signature,
  cy23_device_mismatch,
  cy23_epoch_mismatch,
  cy23_sequence_replay,
  cy23_lease_expired,
  cy23_stale_calibration,
  cy23_unhealthy_machine,
  force_limit_exceeded,
  invalid_telemetry,
  human_pause,
  arm_requires_zero,
  reset_requires_zero,
  reset_cause_active,
  reset_complete,
  dither_recovery_active,
  command_saturated
};

struct Vec6 {
  std::array<double, 6> v{0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
};

struct SF0HardwareContract {
  bool estop_active{false};
  bool shutter_interlock_open{false};
  bool loto_required{false};
  bool loto_proven_dead{false};              // Fail-closed default
  std::uint8_t surviving_brake_circuits{0};  // Fail-closed default; requires >= 2 of 3 independent circuits
};

struct SignedEnvelope {
  std::uint32_t device_id{0};
  std::uint32_t map_epoch_id{0};
  std::uint64_t sequence{0};
  double lease_age_s{0.0};
  bool signature_valid{false};    // Fail-closed default
  bool calibration_fresh{false};  // Fail-closed default
  bool machine_health_ok{false};  // Fail-closed default
};

struct ImpedanceLimits {
  double max_force_n{120.0};
  double jam_dither_threshold_n{92.0};
  double max_torque_nm{35.0};
  double lease_timeout_s{2.0};
  double stiffness_trans_n_per_m{1800.0};
  double damping_trans_ns_per_m{95.0};
  double stiffness_rot_nm_per_rad{28.0};
  double damping_rot_nms_per_rad{3.2};
};

struct CycleInputs {
  SF0HardwareContract sf0{};
  SignedEnvelope envelope{};
  Vec6 pose_error{};         // x_desired - x_actual [m, m, m, rad, rad, rad]
  Vec6 vel_error{};          // v_desired - v_actual [m/s..., rad/s...]
  Vec6 measured_wrench{};    // F/T sensor reading [N, N, N, Nm, Nm, Nm]
  bool pause{false};
  bool arm_request{false};
  bool reset_request{false};
};

struct TransportFrame {
  enum class BusKind { canopen_pdo, ethercat_pdo, ros2_wrench_stamped };
  BusKind bus{BusKind::ethercat_pdo};
  std::uint32_t device_id{0};
  std::uint64_t sequence{0};
  bool motion_inhibited{true};
  Vec6 wrench_cmd{};
};

struct CycleDecision {
  GateState state{GateState::disabled};
  Vec6 wrench_cmd{};
  bool dither_recovery{false};
  std::vector<GateReason> reasons{GateReason::disabled};
  TransportFrame frame{};
};

class SafetyImpedanceGate final {
 public:
  explicit SafetyImpedanceGate(std::uint32_t expected_device_id, std::uint32_t expected_epoch_id,
                               ImpedanceLimits limits = {})
      : expected_device_id_(expected_device_id),
        expected_epoch_id_(expected_epoch_id),
        limits_(limits) {
    if (!std::isfinite(limits_.max_force_n) || limits_.max_force_n <= 0.0 ||
        !std::isfinite(limits_.jam_dither_threshold_n) || limits_.jam_dither_threshold_n <= 0.0 ||
        limits_.jam_dither_threshold_n > limits_.max_force_n ||
        !std::isfinite(limits_.max_torque_nm) || limits_.max_torque_nm <= 0.0 ||
        !std::isfinite(limits_.lease_timeout_s) || limits_.lease_timeout_s <= 0.0 ||
        !std::isfinite(limits_.stiffness_trans_n_per_m) || limits_.stiffness_trans_n_per_m <= 0.0 ||
        !std::isfinite(limits_.damping_trans_ns_per_m) || limits_.damping_trans_ns_per_m < 0.0 ||
        !std::isfinite(limits_.stiffness_rot_nm_per_rad) || limits_.stiffness_rot_nm_per_rad <= 0.0 ||
        !std::isfinite(limits_.damping_rot_nms_per_rad) || limits_.damping_rot_nms_per_rad < 0.0) {
      throw std::invalid_argument("ImpedanceLimits must be finite and strictly valid");
    }
  }

  CycleDecision step(const CycleInputs& in) {
    std::vector<GateReason> causes;

    // Layer 0 (SF0): hardware-independent safety chain always evaluated first.
    if (in.sf0.estop_active) causes.push_back(GateReason::sf0_estop);
    if (in.sf0.surviving_brake_circuits < 2) causes.push_back(GateReason::sf0_brake_redundancy_lost);
    if (in.sf0.shutter_interlock_open) causes.push_back(GateReason::sf0_shutter_interlock_open);
    if (in.sf0.loto_required && !in.sf0.loto_proven_dead) {
      causes.push_back(GateReason::sf0_loto_not_proven_dead);
    }

    // Telemetry finiteness check
    const bool telemetry_ok = finite_vec(in.pose_error) && finite_vec(in.vel_error) &&
                              finite_vec(in.measured_wrench) &&
                              std::isfinite(in.envelope.lease_age_s) &&
                              in.envelope.lease_age_s >= 0.0;
    if (!telemetry_ok) causes.push_back(GateReason::invalid_telemetry);

    // Layer 1 (CY-23) signed envelope checks when armed, arming, OR resetting a latched fault/stop
    if (state_ == GateState::armed || in.arm_request || in.reset_request) {
      if (!in.envelope.signature_valid) causes.push_back(GateReason::cy23_bad_signature);
      if (in.envelope.device_id != expected_device_id_) causes.push_back(GateReason::cy23_device_mismatch);
      if (in.envelope.map_epoch_id != expected_epoch_id_) causes.push_back(GateReason::cy23_epoch_mismatch);
      if (has_accepted_sequence_ && in.envelope.sequence <= last_sequence_) {
        causes.push_back(GateReason::cy23_sequence_replay);
      }
      if (std::isfinite(in.envelope.lease_age_s) && in.envelope.lease_age_s > limits_.lease_timeout_s) {
        causes.push_back(GateReason::cy23_lease_expired);
      }
      if (!in.envelope.calibration_fresh) causes.push_back(GateReason::cy23_stale_calibration);
      if (!in.envelope.machine_health_ok) causes.push_back(GateReason::cy23_unhealthy_machine);
    }

    // Measured contact wrench hard-limit fault (> 120 N or > 35 Nm latches fault immediately)
    if (telemetry_ok) {
      const double f_mag = std::hypot(in.measured_wrench.v[0], in.measured_wrench.v[1], in.measured_wrench.v[2]);
      const double t_mag = std::hypot(in.measured_wrench.v[3], in.measured_wrench.v[4], in.measured_wrench.v[5]);
      if (!std::isfinite(f_mag) || !std::isfinite(t_mag)) {
        causes.push_back(GateReason::invalid_telemetry);
      } else if (f_mag > limits_.max_force_n || t_mag > limits_.max_torque_nm) {
        causes.push_back(GateReason::force_limit_exceeded);
      }
    }

    if (in.pause) causes.push_back(GateReason::human_pause);

    const bool protective_cause = std::any_of(causes.begin(), causes.end(), [](GateReason r) {
      return r != GateReason::human_pause;
    });

    std::vector<GateReason> reasons;
    if (protective_cause) {
      state_ = GateState::fault;
      latched_ = causes;
      reasons = latched_;
      if (in.reset_request) reasons.push_back(GateReason::reset_cause_active);
    } else if (!causes.empty()) {
      if (state_ == GateState::fault) {
        // Never downgrade a latched fault on human_pause.
        reasons = latched_;
        for (const auto r : causes) {
          if (std::find(reasons.begin(), reasons.end(), r) == reasons.end()) reasons.push_back(r);
        }
        if (in.reset_request) reasons.push_back(GateReason::reset_cause_active);
      } else {
        state_ = GateState::stopped;
        latched_ = causes;
        reasons = latched_;
        if (in.reset_request) reasons.push_back(GateReason::reset_cause_active);
      }
    } else if (in.reset_request) {
      if (state_ == GateState::stopped || state_ == GateState::fault) {
        if (!zero_vec(in.pose_error) || !zero_vec(in.vel_error)) {
          reasons = latched_;
          reasons.push_back(GateReason::reset_requires_zero);
        } else {
          state_ = GateState::disabled;
          has_accepted_sequence_ = true;
          last_sequence_ = in.envelope.sequence;
          latched_ = {GateReason::reset_complete};
          reasons = latched_;
        }
      } else {
        reasons = latched_;
      }
    } else if (state_ == GateState::stopped || state_ == GateState::fault) {
      reasons = latched_;
    } else if (state_ == GateState::disabled) {
      if (in.arm_request && zero_vec(in.pose_error) && zero_vec(in.vel_error)) {
        state_ = GateState::armed;
        has_accepted_sequence_ = true;
        last_sequence_ = in.envelope.sequence;
        latched_ = {GateReason::armed};
        return {state_, {}, false, latched_, make_frame(in.envelope.sequence, false, {})};
      } else if (in.arm_request) {
        latched_ = {GateReason::arm_requires_zero};
      } else {
        latched_ = {GateReason::disabled};
      }
      reasons = latched_;
    }

    if (state_ != GateState::armed) {
      return {state_, {}, false, reasons, make_frame(in.envelope.sequence, true, {})};
    }

    has_accepted_sequence_ = true;
    last_sequence_ = in.envelope.sequence;

    // 6-DOF Cartesian impedance law F = K*e + B*de with overflow fail-closed and std::hypot norm saturation.
    Vec6 raw{};
    for (std::size_t i = 0; i < 3; ++i) {
      raw.v[i] = limits_.stiffness_trans_n_per_m * in.pose_error.v[i] +
                 limits_.damping_trans_ns_per_m * in.vel_error.v[i];
    }
    for (std::size_t i = 3; i < 6; ++i) {
      raw.v[i] = limits_.stiffness_rot_nm_per_rad * in.pose_error.v[i] +
                 limits_.damping_rot_nms_per_rad * in.vel_error.v[i];
    }
    if (!finite_vec(raw)) {
      state_ = GateState::fault;
      latched_ = {GateReason::invalid_telemetry};
      return {state_, {}, false, latched_, make_frame(in.envelope.sequence, true, {})};
    }

    bool saturated = false;
    const double raw_f_norm = std::hypot(raw.v[0], raw.v[1], raw.v[2]);
    const double raw_t_norm = std::hypot(raw.v[3], raw.v[4], raw.v[5]);
    if (!std::isfinite(raw_f_norm) || !std::isfinite(raw_t_norm)) {
      state_ = GateState::fault;
      latched_ = {GateReason::invalid_telemetry};
      return {state_, {}, false, latched_, make_frame(in.envelope.sequence, true, {})};
    }
    if (raw_f_norm > limits_.max_force_n) {
      const double scale = limits_.max_force_n / raw_f_norm;
      for (std::size_t i = 0; i < 3; ++i) raw.v[i] *= scale;
      saturated = true;
    }
    if (raw_t_norm > limits_.max_torque_nm) {
      const double scale = limits_.max_torque_nm / raw_t_norm;
      for (std::size_t i = 3; i < 6; ++i) raw.v[i] *= scale;
      saturated = true;
    }

    const double meas_f_norm = std::hypot(in.measured_wrench.v[0], in.measured_wrench.v[1], in.measured_wrench.v[2]);
    const bool dither = meas_f_norm >= limits_.jam_dither_threshold_n;

    latched_ = {GateReason::ok};
    if (dither) latched_.push_back(GateReason::dither_recovery_active);
    if (saturated) latched_.push_back(GateReason::command_saturated);
    return {state_, raw, dither, latched_, make_frame(in.envelope.sequence, false, raw)};
  }

  GateState state() const { return state_; }

 private:
  static bool finite_vec(const Vec6& x) {
    for (double c : x.v) {
      if (!std::isfinite(c)) return false;
    }
    return true;
  }

  static bool zero_vec(const Vec6& x) {
    for (double c : x.v) {
      if (std::abs(c) > 1e-12) return false;
    }
    return true;
  }

  TransportFrame make_frame(std::uint64_t seq, bool inhibited, const Vec6& cmd) const {
    return {TransportFrame::BusKind::ethercat_pdo, expected_device_id_, seq, inhibited, cmd};
  }

  std::uint32_t expected_device_id_;
  std::uint32_t expected_epoch_id_;
  ImpedanceLimits limits_;
  GateState state_{GateState::disabled};
  bool has_accepted_sequence_{false};
  std::uint64_t last_sequence_{0};
  std::vector<GateReason> latched_{GateReason::disabled};
};

}  // namespace oce::acms_v2

#endif

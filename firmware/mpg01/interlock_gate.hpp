// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference for OCE-MPG-01.
// No MCU, PLC, safety-relay, GPIO, or physical actuator API.
#ifndef OCE_MPG01_INTERLOCK_GATE_HPP
#define OCE_MPG01_INTERLOCK_GATE_HPP

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace oce::mpg01 {

enum class State { disabled, armed, inhibited, fault_latched };

enum class Reason {
  ok,
  disabled,
  armed,
  reset_complete,
  estop_tripped,
  light_curtain_breach,
  vehicle_over_envelope,
  mutual_exclusion_block,
  latch_fault,
  hydraulic_pressure_drop,
  limit_switch_fault,
  slack_chain_fault,
  oil_overtemp_inhibit,
  hpu_power_cap_defer,
  reset_cause_active,
  reset_requires_zero,
  arm_requires_zero
};

enum class MoveKind { shuttle_left, shuttle_right, lift_up, lift_down };
enum class DriveArchitecture { hyd_2to1, chain_hoist };

struct Config {
  int levels{2};
  int bays{3};
  std::vector<int> horizontal_slide_levels{0};
  DriveArchitecture drive_architecture{DriveArchitecture::hyd_2to1};
  double max_vehicle_mass_kg{2200.0};
  double max_vehicle_length_m{4.90};
  double max_vehicle_width_m{2.05};
  double max_vehicle_height_m{1.85};
  double latch_free_drop_height_m{0.015};
  double oil_temp_inhibit_c{65.0};
  double oil_temp_resume_c{60.0};
  int max_concurrent_lift_bays{1};
  double hpu_nominal_rating_w{10000.0};
};

struct FaultFlags {
  bool estop_active{false};
  bool light_curtain_breached{false};
  bool latch_fault{false};
  bool hydraulic_pressure_drop{false};
  bool limit_switch_fault{false};
  bool slack_chain_fault{false};
};

struct VehicleEnvelope {
  double mass_kg{0.0};
  double length_m{0.0};
  double width_m{0.0};
  double height_m{0.0};
};

struct MoveRequest {
  MoveKind kind{MoveKind::shuttle_left};
  int from_level{0};
  int from_bay{0};
  int to_level{0};
  int to_bay{0};
};

struct MoveEvaluationInput {
  // Occupancy bitmap flattened row-major: occupied[level * bays + bay] == true iff pallet present.
  std::vector<bool> occupied{};
  MoveRequest move{};
  double oil_temp_c{25.0};
  int active_lift_bays{0};
  double active_hpu_power_w{0.0};
  double requested_move_hpu_power_w{0.0};
  FaultFlags faults{};
  std::vector<int> active_vertical_bays{};
};

struct Decision {
  State state{State::disabled};
  bool permitted{false};
  std::vector<Reason> reasons{Reason::disabled};
  double required_arrest_drop_m{0.0};
};

inline const char* to_string(State state) noexcept {
  switch (state) {
    case State::disabled:
      return "DISABLED";
    case State::armed:
      return "ARMED";
    case State::inhibited:
      return "INHIBITED";
    case State::fault_latched:
      return "FAULT_LATCHED";
  }
  return "UNKNOWN";
}

inline const char* to_string(Reason reason) noexcept {
  switch (reason) {
    case Reason::ok:
      return "OK";
    case Reason::disabled:
      return "DISABLED";
    case Reason::armed:
      return "ARMED";
    case Reason::reset_complete:
      return "RESET_COMPLETE";
    case Reason::estop_tripped:
      return "ESTOP_TRIPPED";
    case Reason::light_curtain_breach:
      return "LIGHT_CURTAIN_BREACH";
    case Reason::vehicle_over_envelope:
      return "VEHICLE_OVER_ENVELOPE";
    case Reason::mutual_exclusion_block:
      return "MUTUAL_EXCLUSION_BLOCK";
    case Reason::latch_fault:
      return "LATCH_FAULT";
    case Reason::hydraulic_pressure_drop:
      return "HYDRAULIC_PRESSURE_DROP";
    case Reason::limit_switch_fault:
      return "LIMIT_SWITCH_FAULT";
    case Reason::slack_chain_fault:
      return "SLACK_CHAIN_FAULT";
    case Reason::oil_overtemp_inhibit:
      return "OIL_OVERTEMP_INHIBIT";
    case Reason::hpu_power_cap_defer:
      return "HPU_POWER_CAP_DEFER";
    case Reason::reset_cause_active:
      return "RESET_CAUSE_ACTIVE";
    case Reason::reset_requires_zero:
      return "RESET_REQUIRES_ZERO";
    case Reason::arm_requires_zero:
      return "ARM_REQUIRES_ZERO";
  }
  return "UNKNOWN";
}

class InterlockGate final {
 public:
  explicit InterlockGate(Config cfg) : cfg_(std::move(cfg)) {
    if (cfg_.levels < 2 || cfg_.bays < 2 || cfg_.max_concurrent_lift_bays < 1) {
      throw std::invalid_argument("InterlockGate grid dimensions and concurrent lift cap must be valid");
    }
    if (cfg_.horizontal_slide_levels.empty()) {
      throw std::invalid_argument("InterlockGate requires at least one horizontal slide level");
    }
    for (const int lvl : cfg_.horizontal_slide_levels) {
      if (lvl < 0 || lvl >= cfg_.levels) {
        throw std::invalid_argument("InterlockGate horizontal slide level out of grid range");
      }
    }
    if (!positive_finite(cfg_.max_vehicle_mass_kg) ||
        !positive_finite(cfg_.max_vehicle_length_m) ||
        !positive_finite(cfg_.max_vehicle_width_m) ||
        !positive_finite(cfg_.max_vehicle_height_m) ||
        !positive_finite(cfg_.latch_free_drop_height_m) ||
        !positive_finite(cfg_.hpu_nominal_rating_w) ||
        !std::isfinite(cfg_.oil_temp_inhibit_c) ||
        !std::isfinite(cfg_.oil_temp_resume_c)) {
      throw std::invalid_argument("InterlockGate physical limits must be finite and positive");
    }
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 &&
        cfg_.oil_temp_resume_c >= cfg_.oil_temp_inhibit_c) {
      throw std::invalid_argument("InterlockGate oil_temp_resume_c must be < oil_temp_inhibit_c");
    }
  }

  State state() const noexcept { return state_; }
  bool oil_inhibit_active() const noexcept { return oil_inhibit_active_; }
  const Config& config() const noexcept { return cfg_; }

  Decision arm(bool motion_command_active) {
    if (state_ == State::fault_latched) {
      return Decision{state_, false, latched_, 0.0};
    }
    if (motion_command_active) {
      latched_ = {Reason::arm_requires_zero};
      return Decision{state_, false, latched_, 0.0};
    }
    state_ = State::armed;
    latched_ = {Reason::armed};
    return Decision{state_, true, latched_, 0.0};
  }

  Decision reset(const FaultFlags& faults, bool motion_command_active) {
    std::vector<Reason> active_causes;
    if (faults.estop_active) active_causes.push_back(Reason::estop_tripped);
    if (faults.light_curtain_breached) active_causes.push_back(Reason::light_curtain_breach);
    if (faults.latch_fault) active_causes.push_back(Reason::latch_fault);
    if (faults.hydraulic_pressure_drop) active_causes.push_back(Reason::hydraulic_pressure_drop);
    if (faults.limit_switch_fault) active_causes.push_back(Reason::limit_switch_fault);
    if (faults.slack_chain_fault) active_causes.push_back(Reason::slack_chain_fault);

    if (!active_causes.empty()) {
      std::vector<Reason> reasons = latched_;
      for (const Reason cause : active_causes) {
        append_unique(reasons, cause);
      }
      append_unique(reasons, Reason::reset_cause_active);
      return Decision{state_, false, std::move(reasons), 0.0};
    }
    if (motion_command_active) {
      std::vector<Reason> reasons = latched_;
      append_unique(reasons, Reason::reset_requires_zero);
      return Decision{state_, false, std::move(reasons), 0.0};
    }

    state_ = State::disabled;
    latched_ = {Reason::reset_complete};
    return Decision{state_, true, latched_, 0.0};
  }

  Decision check_vehicle_envelope(const VehicleEnvelope& vehicle) const {
    const bool within_bounds =
        within_positive_limit(vehicle.mass_kg, cfg_.max_vehicle_mass_kg) &&
        within_positive_limit(vehicle.length_m, cfg_.max_vehicle_length_m) &&
        within_positive_limit(vehicle.width_m, cfg_.max_vehicle_width_m) &&
        within_positive_limit(vehicle.height_m, cfg_.max_vehicle_height_m);
    if (!within_bounds) {
      return Decision{State::inhibited, false, {Reason::vehicle_over_envelope}, 0.0};
    }
    return Decision{state_, true, {Reason::ok}, 0.0};
  }

  Decision evaluate_move(const MoveEvaluationInput& input) {
    std::vector<Reason> latching_causes;
    double arrest_drop_m = 0.0;

    const bool telemetry_invalid =
        !std::isfinite(input.oil_temp_c) ||
        !std::isfinite(input.active_hpu_power_w) ||
        input.active_hpu_power_w < 0.0 ||
        !std::isfinite(input.requested_move_hpu_power_w) ||
        input.requested_move_hpu_power_w < 0.0 ||
        input.active_lift_bays < 0;

    if (input.faults.estop_active) {
      latching_causes.push_back(Reason::estop_tripped);
    }
    if (input.faults.light_curtain_breached) {
      latching_causes.push_back(Reason::light_curtain_breach);
    }
    if (input.faults.hydraulic_pressure_drop) {
      latching_causes.push_back(Reason::hydraulic_pressure_drop);
      arrest_drop_m = cfg_.latch_free_drop_height_m;
    }
    if (input.faults.latch_fault) {
      latching_causes.push_back(Reason::latch_fault);
    }
    if (input.faults.limit_switch_fault || telemetry_invalid) {
      latching_causes.push_back(Reason::limit_switch_fault);
    }
    if (input.faults.slack_chain_fault) {
      latching_causes.push_back(Reason::slack_chain_fault);
    }

    // SR-MPG-003 / SR-MPG-007: Hardwired mutual exclusion check independent of sequencer.
    const std::size_t expected_cells =
        static_cast<std::size_t>(cfg_.levels) * static_cast<std::size_t>(cfg_.bays);
    const int sr = input.move.from_level;
    const int sc = input.move.from_bay;
    const int dr = input.move.to_level;
    const int dc = input.move.to_bay;

    const bool bounds_ok =
        input.occupied.size() == expected_cells &&
        sr >= 0 && sr < cfg_.levels &&
        sc >= 0 && sc < cfg_.bays &&
        dr >= 0 && dr < cfg_.levels &&
        dc >= 0 && dc < cfg_.bays;

    if (!bounds_ok) {
      latching_causes.push_back(Reason::mutual_exclusion_block);
    } else {
      const std::size_t src_idx =
          static_cast<std::size_t>(sr) * static_cast<std::size_t>(cfg_.bays) +
          static_cast<std::size_t>(sc);
      const std::size_t dst_idx =
          static_cast<std::size_t>(dr) * static_cast<std::size_t>(cfg_.bays) +
          static_cast<std::size_t>(dc);
      if (!input.occupied[src_idx] || input.occupied[dst_idx]) {
        latching_causes.push_back(Reason::mutual_exclusion_block);
      }

      if (input.move.kind == MoveKind::shuttle_left ||
          input.move.kind == MoveKind::shuttle_right) {
        const int expected_dc =
            (input.move.kind == MoveKind::shuttle_left) ? (sc - 1) : (sc + 1);
        const bool slide_level_ok =
            std::find(cfg_.horizontal_slide_levels.begin(),
                      cfg_.horizontal_slide_levels.end(), sr) !=
            cfg_.horizontal_slide_levels.end();
        if (!slide_level_ok || sr != dr || dc != expected_dc) {
          latching_causes.push_back(Reason::mutual_exclusion_block);
        }
        const bool vertical_conflict =
            std::find(input.active_vertical_bays.begin(),
                      input.active_vertical_bays.end(), sc) !=
                input.active_vertical_bays.end() ||
            std::find(input.active_vertical_bays.begin(),
                      input.active_vertical_bays.end(), dc) !=
                input.active_vertical_bays.end();
        if (vertical_conflict) {
          latching_causes.push_back(Reason::mutual_exclusion_block);
        }
      } else if (input.move.kind == MoveKind::lift_up) {
        if (sc != dc || dr != sr + 1) {
          latching_causes.push_back(Reason::mutual_exclusion_block);
        }
      } else if (input.move.kind == MoveKind::lift_down) {
        if (sc != dc || dr != sr - 1) {
          latching_causes.push_back(Reason::mutual_exclusion_block);
        }
      } else {
        latching_causes.push_back(Reason::mutual_exclusion_block);
      }
    }

    if (!latching_causes.empty()) {
      if (state_ == State::fault_latched) {
        for (const Reason cause : latching_causes) {
          append_unique(latched_, cause);
        }
      } else {
        latched_.clear();
        for (const Reason cause : latching_causes) {
          append_unique(latched_, cause);
        }
      }
      state_ = State::fault_latched;
      return Decision{state_, false, latched_, arrest_drop_m};
    }

    // Latched faults never clear automatically when inputs return to nominal (SR-MPG-004).
    if (state_ == State::fault_latched) {
      return Decision{state_, false, latched_, 0.0};
    }
    if (state_ == State::disabled) {
      return Decision{state_, false, {Reason::disabled}, 0.0};
    }

    // SR-MPG-010: Thermal oil over-temperature inhibit with hysteresis (hyd_2to1 only).
    const bool is_vertical =
        input.move.kind == MoveKind::lift_up || input.move.kind == MoveKind::lift_down;
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 && is_vertical) {
      if (input.oil_temp_c >= cfg_.oil_temp_inhibit_c) {
        oil_inhibit_active_ = true;
      } else if (input.oil_temp_c <= cfg_.oil_temp_resume_c) {
        oil_inhibit_active_ = false;
      }
      if (oil_inhibit_active_) {
        state_ = State::inhibited;
        return Decision{state_, false, {Reason::oil_overtemp_inhibit}, 0.0};
      }

      // Sequential HPU bay-interlock (DI-MPG-HYD-P001 / AN-MPG-001A).
      if (input.active_lift_bays >= cfg_.max_concurrent_lift_bays ||
          input.active_hpu_power_w + input.requested_move_hpu_power_w >
              cfg_.hpu_nominal_rating_w + 1e-6) {
        state_ = State::inhibited;
        return Decision{state_, false, {Reason::hpu_power_cap_defer}, 0.0};
      }
    }

    state_ = State::armed;
    return Decision{state_, true, {Reason::ok}, 0.0};
  }

 private:
  static bool positive_finite(double value) noexcept {
    return std::isfinite(value) && value > 0.0;
  }

  static bool within_positive_limit(double value, double limit) noexcept {
    return std::isfinite(value) && value > 0.0 && value <= limit;
  }

  static void append_unique(std::vector<Reason>& dest, Reason value) {
    if (std::find(dest.begin(), dest.end(), value) == dest.end()) {
      dest.push_back(value);
    }
  }

  Config cfg_;
  State state_{State::disabled};
  std::vector<Reason> latched_{Reason::disabled};
  bool oil_inhibit_active_{false};
};

}  // namespace oce::mpg01

#endif  // OCE_MPG01_INTERLOCK_GATE_HPP

// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference (v2) for OCE-MPG-01.
// No MCU, PLC, safety-relay, GPIO, or physical actuator API.
#ifndef OCE_MPG01_INTERLOCK_GATE_V2_HPP
#define OCE_MPG01_INTERLOCK_GATE_V2_HPP

#include "interlock_gate.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <utility>
#include <vector>

namespace oce::mpg01::v2 {

using oce::mpg01::Config;
using oce::mpg01::DriveArchitecture;
using oce::mpg01::FaultFlags;
using oce::mpg01::MoveKind;
using oce::mpg01::MoveRequest;
using oce::mpg01::State;
using oce::mpg01::VehicleEnvelope;

enum class OilGrade { iso_vg46, hvlp_vg32 };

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
  arm_requires_zero,
  sensor_discordance,
  cylinder_skew_fault,
  rear_bumper_impact,
  oil_cold_cavitation_inhibit,
  cooler_fan_stall_derate,
  bay_quarantined,
  ev_dock_energized_block,
  backup_power_cap_defer
};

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
    case Reason::sensor_discordance:
      return "SENSOR_DISCORDANCE";
    case Reason::cylinder_skew_fault:
      return "CYLINDER_SKEW_FAULT";
    case Reason::rear_bumper_impact:
      return "REAR_BUMPER_IMPACT";
    case Reason::oil_cold_cavitation_inhibit:
      return "OIL_COLD_CAVITATION_INHIBIT";
    case Reason::cooler_fan_stall_derate:
      return "COOLER_FAN_STALL_DERATE";
    case Reason::bay_quarantined:
      return "BAY_QUARANTINED";
    case Reason::ev_dock_energized_block:
      return "EV_DOCK_ENERGIZED_BLOCK";
    case Reason::backup_power_cap_defer:
      return "BACKUP_POWER_CAP_DEFER";
  }
  return "UNKNOWN";
}

struct ConfigV2 {
  OilGrade oil_grade{OilGrade::iso_vg46};
  double sensor_discordance_window_ms{20.0};
  double cylinder_skew_trip_mm{25.0};
  double oil_cold_floor_vg46_c{-4.46};
  double oil_cold_floor_hvlp32_c{-16.45};
  double oil_cold_resume_hysteresis_k{3.0};
  double cooler_fan_on_c{55.0};
  double cooler_fan_off_c{50.0};
  double cooler_fan_stall_ms{2000.0};
  double derated_inhibit_c{60.0};
  double derated_resume_c{55.0};

  double cold_floor_c() const noexcept {
    return (oil_grade == OilGrade::iso_vg46) ? oil_cold_floor_vg46_c : oil_cold_floor_hvlp32_c;
  }
};

struct MoveEvaluationInputV2 {
  std::vector<bool> occupied{};
  MoveRequest move{};
  double oil_temp_c{25.0};
  int active_lift_bays{0};
  double active_hpu_power_w{0.0};
  double requested_move_hpu_power_w{0.0};
  FaultFlags faults{};
  std::vector<int> active_vertical_bays{};
  double scan_dt_ms{10.0};
  bool channel_b_present{false};
  FaultFlags channel_b{};
  double cylinder_skew_mm{0.0};
  bool rear_bumper_contact{false};
  std::vector<int> quarantined_bays{};
  std::vector<std::pair<int, int>> ev_dock_energized_cells{};
  bool on_backup_power{false};
  double backup_inverter_rating_w{0.0};
  bool cooler_fan_tach_ok{true};
};

struct DecisionV2 {
  State state{State::disabled};
  bool permitted{false};
  std::vector<Reason> reasons{Reason::disabled};
  double required_arrest_drop_m{0.0};
  bool cooler_fan_command{false};
  bool fan_stall_derate{false};
};

class InterlockGateV2 final {
 public:
  explicit InterlockGateV2(Config cfg, ConfigV2 v2 = ConfigV2{})
      : cfg_(std::move(cfg)), v2_(v2) {
    if (cfg_.levels < 2 || cfg_.bays < 2 || cfg_.max_concurrent_lift_bays < 1) {
      throw std::invalid_argument("InterlockGateV2 grid dimensions and concurrent lift cap must be valid");
    }
    if (cfg_.horizontal_slide_levels.empty()) {
      throw std::invalid_argument("InterlockGateV2 requires at least one horizontal slide level");
    }
    for (const int lvl : cfg_.horizontal_slide_levels) {
      if (lvl < 0 || lvl >= cfg_.levels) {
        throw std::invalid_argument("InterlockGateV2 horizontal slide level out of grid range");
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
      throw std::invalid_argument("InterlockGateV2 physical limits must be finite and positive");
    }
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 &&
        cfg_.oil_temp_resume_c >= cfg_.oil_temp_inhibit_c) {
      throw std::invalid_argument("InterlockGateV2 oil_temp_resume_c must be < oil_temp_inhibit_c");
    }
    if (!positive_finite(v2_.sensor_discordance_window_ms) ||
        !positive_finite(v2_.cylinder_skew_trip_mm) ||
        !positive_finite(v2_.oil_cold_resume_hysteresis_k) ||
        !positive_finite(v2_.cooler_fan_stall_ms) ||
        !std::isfinite(v2_.oil_cold_floor_vg46_c) ||
        !std::isfinite(v2_.oil_cold_floor_hvlp32_c) ||
        !std::isfinite(v2_.cooler_fan_on_c) ||
        !std::isfinite(v2_.cooler_fan_off_c) ||
        !std::isfinite(v2_.derated_inhibit_c) ||
        !std::isfinite(v2_.derated_resume_c)) {
      throw std::invalid_argument("InterlockGateV2 v2 thresholds must be finite and valid");
    }
    if (v2_.cooler_fan_off_c >= v2_.cooler_fan_on_c) {
      throw std::invalid_argument("InterlockGateV2 cooler_fan_off_c must be < cooler_fan_on_c");
    }
    if (v2_.derated_resume_c >= v2_.derated_inhibit_c) {
      throw std::invalid_argument("InterlockGateV2 derated_resume_c must be < derated_inhibit_c");
    }
  }

  State state() const noexcept { return state_; }
  bool oil_inhibit_active() const noexcept { return oil_inhibit_active_; }
  bool cold_inhibit_active() const noexcept { return cold_inhibit_active_; }
  bool cooler_fan_command() const noexcept { return cooler_fan_command_; }
  bool fan_stall_derate() const noexcept { return fan_stall_derate_; }
  double effective_inhibit_c() const noexcept {
    return fan_stall_derate_ ? v2_.derated_inhibit_c : cfg_.oil_temp_inhibit_c;
  }
  const Config& config() const noexcept { return cfg_; }
  const ConfigV2& config_v2() const noexcept { return v2_; }

  DecisionV2 arm(bool motion_command_active) {
    if (state_ == State::fault_latched) {
      return make_decision(state_, false, latched_, 0.0);
    }
    if (motion_command_active) {
      latched_ = {Reason::arm_requires_zero};
      return make_decision(state_, false, latched_, 0.0);
    }
    state_ = State::armed;
    latched_ = {Reason::armed};
    return make_decision(state_, true, latched_, 0.0);
  }

  DecisionV2 reset(
      const FaultFlags& faults_a,
      bool motion_command_active,
      bool channel_b_present = false,
      const FaultFlags& faults_b = FaultFlags{},
      double cylinder_skew_mm = 0.0,
      bool rear_bumper_contact = false) {
    const std::array<bool, 6> ch_a = unpack_flags(faults_a);
    const std::array<bool, 6> ch_b = channel_b_present ? unpack_flags(faults_b) : ch_a;
    std::array<bool, 6> eff{};
    bool any_mismatch = false;
    for (std::size_t i = 0; i < 6; ++i) {
      eff[i] = ch_a[i] || ch_b[i];
      if (channel_b_present && (ch_a[i] != ch_b[i])) {
        any_mismatch = true;
      }
    }
    const bool skew_finite = std::isfinite(cylinder_skew_mm);

    std::vector<Reason> active_causes;
    if (eff[0]) active_causes.push_back(Reason::estop_tripped);
    if (eff[1]) active_causes.push_back(Reason::light_curtain_breach);
    if (eff[2]) active_causes.push_back(Reason::latch_fault);
    if (eff[3]) active_causes.push_back(Reason::hydraulic_pressure_drop);
    if (eff[4] || !skew_finite) active_causes.push_back(Reason::limit_switch_fault);
    if (eff[5]) active_causes.push_back(Reason::slack_chain_fault);
    if (any_mismatch) active_causes.push_back(Reason::sensor_discordance);
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 &&
        skew_finite && std::abs(cylinder_skew_mm) >= v2_.cylinder_skew_trip_mm) {
      active_causes.push_back(Reason::cylinder_skew_fault);
    }
    if (rear_bumper_contact) active_causes.push_back(Reason::rear_bumper_impact);

    if (!active_causes.empty()) {
      std::vector<Reason> reasons = latched_;
      for (const Reason cause : active_causes) {
        append_unique(reasons, cause);
      }
      append_unique(reasons, Reason::reset_cause_active);
      return make_decision(state_, false, std::move(reasons), 0.0);
    }
    if (motion_command_active) {
      std::vector<Reason> reasons = latched_;
      append_unique(reasons, Reason::reset_requires_zero);
      return make_decision(state_, false, std::move(reasons), 0.0);
    }

    state_ = State::disabled;
    latched_ = {Reason::reset_complete};
    discordance_ms_.fill(0.0);
    cooler_fan_stall_ms_ = 0.0;
    fan_stall_derate_ = false;
    return make_decision(state_, true, latched_, 0.0);
  }

  DecisionV2 check_vehicle_envelope(const VehicleEnvelope& vehicle) const {
    const bool within_bounds =
        within_positive_limit(vehicle.mass_kg, cfg_.max_vehicle_mass_kg) &&
        within_positive_limit(vehicle.length_m, cfg_.max_vehicle_length_m) &&
        within_positive_limit(vehicle.width_m, cfg_.max_vehicle_width_m) &&
        within_positive_limit(vehicle.height_m, cfg_.max_vehicle_height_m);
    if (!within_bounds) {
      return make_decision(State::inhibited, false, {Reason::vehicle_over_envelope}, 0.0);
    }
    return make_decision(state_, true, {Reason::ok}, 0.0);
  }

  DecisionV2 evaluate_move(const MoveEvaluationInputV2& input) {
    // Step 1: v2 telemetry validation (fail closed -> LIMIT_SWITCH_FAULT)
    const bool dt_valid = std::isfinite(input.scan_dt_ms) &&
                          input.scan_dt_ms > 0.0 && input.scan_dt_ms <= 1000.0;
    const bool skew_finite = std::isfinite(input.cylinder_skew_mm);
    const bool oil_finite = std::isfinite(input.oil_temp_c);
    const bool backup_valid = input.on_backup_power
                                  ? (std::isfinite(input.backup_inverter_rating_w) &&
                                     input.backup_inverter_rating_w > 0.0)
                                  : (std::isfinite(input.backup_inverter_rating_w) &&
                                     input.backup_inverter_rating_w >= 0.0);
    bool quar_valid = true;
    for (const int b : input.quarantined_bays) {
      if (b < 0 || b >= cfg_.bays) {
        quar_valid = false;
        break;
      }
    }
    bool dock_valid = true;
    for (const auto& cell : input.ev_dock_energized_cells) {
      if (cell.first < 0 || cell.first >= cfg_.levels ||
          cell.second < 0 || cell.second >= cfg_.bays) {
        dock_valid = false;
        break;
      }
    }
    const bool v2_telemetry_invalid =
        !dt_valid || !skew_finite || !backup_valid || !quar_valid || !dock_valid;

    // Step 2: Cooler fan hysteresis and stall timer (hyd_2to1, finite oil_temp_c)
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 && oil_finite) {
      if (input.oil_temp_c >= v2_.cooler_fan_on_c) {
        cooler_fan_command_ = true;
      } else if (input.oil_temp_c <= v2_.cooler_fan_off_c) {
        cooler_fan_command_ = false;
      }
      if (dt_valid) {
        if (cooler_fan_command_ && !input.cooler_fan_tach_ok) {
          cooler_fan_stall_ms_ += input.scan_dt_ms;
          if (cooler_fan_stall_ms_ >= v2_.cooler_fan_stall_ms) {
            fan_stall_derate_ = true;
          }
        } else {
          cooler_fan_stall_ms_ = 0.0;
        }
      }
    }

    // Step 3: Dual-channel 1oo2 OR and discordance timers
    const std::array<bool, 6> ch_a = unpack_flags(input.faults);
    const std::array<bool, 6> ch_b = input.channel_b_present ? unpack_flags(input.channel_b) : ch_a;
    std::array<bool, 6> eff{};
    for (std::size_t i = 0; i < 6; ++i) {
      eff[i] = ch_a[i] || ch_b[i];
      if (dt_valid) {
        if (input.channel_b_present && (ch_a[i] != ch_b[i])) {
          discordance_ms_[i] += input.scan_dt_ms;
        } else {
          discordance_ms_[i] = 0.0;
        }
      }
    }
    bool any_discordance = false;
    for (const double t_ms : discordance_ms_) {
      if (t_ms >= v2_.sensor_discordance_window_ms) {
        any_discordance = true;
        break;
      }
    }

    // Step 4: v1 latching causes (with effective 1oo2 OR flags) + v2 latching causes
    std::vector<Reason> latching_causes;
    double arrest_drop_m = 0.0;

    const bool v1_telemetry_invalid =
        !oil_finite ||
        !std::isfinite(input.active_hpu_power_w) ||
        input.active_hpu_power_w < 0.0 ||
        !std::isfinite(input.requested_move_hpu_power_w) ||
        input.requested_move_hpu_power_w < 0.0 ||
        input.active_lift_bays < 0;

    if (eff[0]) {
      latching_causes.push_back(Reason::estop_tripped);
    }
    if (eff[1]) {
      latching_causes.push_back(Reason::light_curtain_breach);
    }
    if (eff[3]) {
      latching_causes.push_back(Reason::hydraulic_pressure_drop);
      arrest_drop_m = cfg_.latch_free_drop_height_m;
    }
    if (eff[2]) {
      latching_causes.push_back(Reason::latch_fault);
    }
    if (eff[4] || v1_telemetry_invalid || v2_telemetry_invalid) {
      latching_causes.push_back(Reason::limit_switch_fault);
    }
    if (eff[5]) {
      latching_causes.push_back(Reason::slack_chain_fault);
    }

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

    const bool is_vertical =
        input.move.kind == MoveKind::lift_up || input.move.kind == MoveKind::lift_down;
    if (any_discordance) {
      latching_causes.push_back(Reason::sensor_discordance);
    }
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 &&
        is_vertical && skew_finite &&
        std::abs(input.cylinder_skew_mm) >= v2_.cylinder_skew_trip_mm) {
      latching_causes.push_back(Reason::cylinder_skew_fault);
    }
    if (input.rear_bumper_contact) {
      latching_causes.push_back(Reason::rear_bumper_impact);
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
      return make_decision(state_, false, latched_, arrest_drop_m);
    }

    // Step 5: Latched / DISABLED early returns (identical to v1)
    if (state_ == State::fault_latched) {
      return make_decision(state_, false, latched_, 0.0);
    }
    if (state_ == State::disabled) {
      return make_decision(state_, false, {Reason::disabled}, 0.0);
    }

    // Step 6: Degraded-bay quarantine (non-latching)
    const bool bay_quarantined =
        std::find(input.quarantined_bays.begin(), input.quarantined_bays.end(), sc) !=
            input.quarantined_bays.end() ||
        std::find(input.quarantined_bays.begin(), input.quarantined_bays.end(), dc) !=
            input.quarantined_bays.end();
    if (bay_quarantined) {
      state_ = State::inhibited;
      return make_decision(state_, false, {Reason::bay_quarantined}, 0.0);
    }

    // Step 7: EV dock energized block on source cell (non-latching)
    const std::pair<int, int> src_cell{sr, sc};
    if (std::find(input.ev_dock_energized_cells.begin(),
                  input.ev_dock_energized_cells.end(), src_cell) !=
        input.ev_dock_energized_cells.end()) {
      state_ = State::inhibited;
      return make_decision(state_, false, {Reason::ev_dock_energized_block}, 0.0);
    }

    // Steps 8 & 9: Hydraulic cold-oil cavitation & over-temperature hysteresis (vertical only)
    if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 && is_vertical) {
      const double cold_floor = v2_.cold_floor_c();
      const double cold_resume = cold_floor + v2_.oil_cold_resume_hysteresis_k;
      if (input.oil_temp_c < cold_floor) {
        cold_inhibit_active_ = true;
      } else if (input.oil_temp_c >= cold_resume) {
        cold_inhibit_active_ = false;
      }
      if (cold_inhibit_active_) {
        state_ = State::inhibited;
        return make_decision(state_, false, {Reason::oil_cold_cavitation_inhibit}, 0.0);
      }

      const double eff_inhibit = fan_stall_derate_ ? v2_.derated_inhibit_c : cfg_.oil_temp_inhibit_c;
      const double eff_resume = fan_stall_derate_ ? v2_.derated_resume_c : cfg_.oil_temp_resume_c;
      if (input.oil_temp_c >= eff_inhibit) {
        oil_inhibit_active_ = true;
      } else if (input.oil_temp_c <= eff_resume) {
        oil_inhibit_active_ = false;
      }
      if (oil_inhibit_active_) {
        state_ = State::inhibited;
        if (fan_stall_derate_) {
          return make_decision(
              state_,
              false,
              {Reason::oil_overtemp_inhibit, Reason::cooler_fan_stall_derate},
              0.0);
        }
        return make_decision(state_, false, {Reason::oil_overtemp_inhibit}, 0.0);
      }
    }

    // Step 10: Backup inverter power cap (all move kinds) or v1 HPU sequential cap
    if (input.on_backup_power) {
      const double cap_w = std::min(cfg_.hpu_nominal_rating_w, input.backup_inverter_rating_w);
      if (input.active_hpu_power_w + input.requested_move_hpu_power_w > cap_w + 1e-6) {
        state_ = State::inhibited;
        return make_decision(state_, false, {Reason::backup_power_cap_defer}, 0.0);
      }
      if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 && is_vertical) {
        if (input.active_lift_bays >= cfg_.max_concurrent_lift_bays) {
          state_ = State::inhibited;
          return make_decision(state_, false, {Reason::hpu_power_cap_defer}, 0.0);
        }
      }
    } else if (cfg_.drive_architecture == DriveArchitecture::hyd_2to1 && is_vertical) {
      if (input.active_lift_bays >= cfg_.max_concurrent_lift_bays ||
          input.active_hpu_power_w + input.requested_move_hpu_power_w >
              cfg_.hpu_nominal_rating_w + 1e-6) {
        state_ = State::inhibited;
        return make_decision(state_, false, {Reason::hpu_power_cap_defer}, 0.0);
      }
    }

    // Step 11: Permitted
    state_ = State::armed;
    return make_decision(state_, true, {Reason::ok}, 0.0);
  }

 private:
  static std::array<bool, 6> unpack_flags(const FaultFlags& f) noexcept {
    return {
        f.estop_active,
        f.light_curtain_breached,
        f.latch_fault,
        f.hydraulic_pressure_drop,
        f.limit_switch_fault,
        f.slack_chain_fault};
  }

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

  DecisionV2 make_decision(
      State st,
      bool perm,
      std::vector<Reason> reasons,
      double arrest_m) const {
    return DecisionV2{st, perm, std::move(reasons), arrest_m, cooler_fan_command_, fan_stall_derate_};
  }

  Config cfg_;
  ConfigV2 v2_;
  State state_{State::disabled};
  std::vector<Reason> latched_{Reason::disabled};
  bool oil_inhibit_active_{false};
  bool cold_inhibit_active_{false};
  bool cooler_fan_command_{false};
  double cooler_fan_stall_ms_{0.0};
  bool fan_stall_derate_{false};
  std::array<double, 6> discordance_ms_{0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
};

}  // namespace oce::mpg01::v2

#endif  // OCE_MPG01_INTERLOCK_GATE_V2_HPP

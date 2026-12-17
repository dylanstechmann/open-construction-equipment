// SPDX-License-Identifier: Apache-2.0
// NON-SAFETY-RATED ACMS-V2 Fleet Bootstrap & Stage 5 Maintenance Swarm Coordinator.
// Concept dispatch arbitration logic only; independent hardwired ISO pod weigh scales,
// crane wind anemometers, BMS SoC contactors, and E-stop relays are primary safeguards
// per ADR-0002. Zero physical field fleet validation performed.

#pragma once

#include <cmath>
#include <cstdint>

namespace acms_v2 {

enum class FleetMode : std::uint8_t {
  none = 0,
  dispatch_build_site = 1,
  dispatch_replication_kit = 2,
  stage5_p2_preventive = 3,
  stage5_p1_urgent = 4,
  t10_rescue_recovery = 5,
};

enum class FleetState : std::uint8_t {
  idle = 0,
  dispatch_build_site = 1,
  dispatch_replication_kit = 2,
  stage5_p2_preventive = 3,
  stage5_p1_urgent = 4,
  t10_rescue_recovery = 5,
  safe_hold = 6,
};

enum class FleetFault : std::uint8_t {
  none = 0,
  estop_active = 1,
  invalid_telemetry = 2,
  machine_double_booking = 3,
  pod_overweight_limit = 4,
  low_soc_return_reserve = 5,
  storm_wind_crane_inhibit = 6,
  crucible_thermal_low = 7,
  rescue_fleet_unavailable = 8,
  stage_timeout = 9,
};

struct FleetConfig {
  double max_pod_gross_t = 20.0;
  double min_vehicle_soc_pct = 25.0;
  double max_crane_wind_mps = 12.0;
  double min_crucible_buffer_mwh = 2.0;
  double max_p1_sla_h = 4.0;
  double stage_timeout_s = 3600.0;
};

struct FleetInputs {
  bool estop_clear = true;
  bool reset_cmd = false;
  FleetMode mode_cmd = FleetMode::none;

  // Site reservation & pod dispatch telemetry
  std::uint32_t requested_site_id = 1;
  bool machine_already_reserved_elsewhere = false;
  double pod_gross_mass_t = 17.92;
  double vehicle_soc_pct = 65.0;
  double thermal_buffer_mwh = 16.0;

  // Weather & selective exterior/indoor authorization
  double wind_gust_mps = 5.0;
  bool force_mset_exterior_cmd = false;
  bool mset_crane_stowed = true;

  // Stage 5 maintenance & T10 rescue telemetry
  bool p1_urgent_alert = false;
  bool stranded_robot_alert = false;
  std::uint32_t available_rescue_vans = 2;
  double predicted_p1_sla_h = 2.15;
  bool mission_complete = false;
};

struct FleetOutputs {
  FleetState state = FleetState::idle;
  FleetFault fault = FleetFault::none;
  std::uint32_t active_site_reservation_id = 0;
  bool pod_dispatch_enable = false;
  bool mset_exterior_dispatch_enable = false;
  bool mset_storm_recall_cmd = false;
  bool replication_fab_enable = false;
  bool mserve_indoor_dispatch_enable = false;
  bool p1_urgent_dispatch_enable = false;
  bool p2_preventive_enable = false;
  bool p2_preempted_for_p1 = false;
  bool t10_rescue_van_dispatch_enable = false;
};

class FleetSwarmCoordinator {
 public:
  explicit FleetSwarmCoordinator(const FleetConfig& cfg = FleetConfig{}) : cfg_(cfg) {
    if (!is_valid_config(cfg_)) {
      state_ = FleetState::safe_hold;
      fault_ = FleetFault::invalid_telemetry;
    }
  }

  FleetState state() const { return state_; }
  FleetFault fault() const { return fault_; }
  std::uint32_t active_site_reservation_id() const { return reserved_site_id_; }

  FleetOutputs step(const FleetInputs& in, double dt_s) {
    const bool reset_edge = in.reset_cmd && !prev_reset_cmd_;
    prev_reset_cmd_ = in.reset_cmd;

    if (!is_valid_config(cfg_)) {
      return trip(FleetFault::invalid_telemetry, in);
    }
    if (!in.estop_clear) {
      return trip(FleetFault::estop_active, in);
    }
    if (!is_valid_inputs(in, dt_s)) {
      return trip(FleetFault::invalid_telemetry, in);
    }
    // Global crucible thermal protection floor across all states.
    if (in.thermal_buffer_mwh < cfg_.min_crucible_buffer_mwh) {
      return trip(FleetFault::crucible_thermal_low, in);
    }
    // Global forced-exterior-crane override above wind limit always trips immediately (0-tick).
    if (in.wind_gust_mps > cfg_.max_crane_wind_mps && in.force_mset_exterior_cmd) {
      return trip(FleetFault::storm_wind_crane_inhibit, in);
    }

    if (state_ == FleetState::safe_hold) {
      const bool t10_unavailable = (in.stranded_robot_alert && in.available_rescue_vans < 1);
      const bool p1_sla_breached =
          (in.p1_urgent_alert && (in.predicted_p1_sla_h <= 0.0 || in.predicted_p1_sla_h > cfg_.max_p1_sla_h));
      if (reset_edge && in.mode_cmd == FleetMode::none && !in.machine_already_reserved_elsewhere &&
          !in.force_mset_exterior_cmd && in.mset_crane_stowed && !t10_unavailable && !p1_sla_breached &&
          in.pod_gross_mass_t <= cfg_.max_pod_gross_t &&
          in.vehicle_soc_pct >= cfg_.min_vehicle_soc_pct &&
          in.thermal_buffer_mwh >= cfg_.min_crucible_buffer_mwh) {
        fault_ = FleetFault::none;
        reserved_site_id_ = 0;
        p2_preempted_ = false;
        preempted_origin_mode_ = FleetMode::none;
        enter(FleetState::idle);
      }
      return build_outputs(in);
    }

    // 1. Run illegal hot-switch guard BEFORE automatic escalations (0-tick reject of unrelated mode switches!).
    if (state_ != FleetState::idle && in.mode_cmd != FleetMode::none) {
      const bool matches_current = (in.mode_cmd == mode_for_state(state_));
      const bool matches_origin =
          (preempted_origin_mode_ != FleetMode::none && in.mode_cmd == preempted_origin_mode_);
      const bool allowed_explicit_escalation =
          (in.stranded_robot_alert && in.mode_cmd == FleetMode::t10_rescue_recovery &&
           (state_ == FleetState::stage5_p2_preventive || state_ == FleetState::stage5_p1_urgent)) ||
          (in.p1_urgent_alert && in.mode_cmd == FleetMode::stage5_p1_urgent &&
           state_ == FleetState::stage5_p2_preventive);
      if (!matches_current && !matches_origin && !allowed_explicit_escalation) {
        return trip(FleetFault::invalid_telemetry, in);
      }
    }

    // 2. Automatic T10 stranded-robot rescue escalation from idle or Stage 5 maintenance.
    if (in.stranded_robot_alert &&
        (state_ == FleetState::idle || state_ == FleetState::stage5_p2_preventive ||
         state_ == FleetState::stage5_p1_urgent)) {
      if (in.available_rescue_vans < 1) {
        return trip(FleetFault::rescue_fleet_unavailable, in);
      }
      if (in.vehicle_soc_pct < cfg_.min_vehicle_soc_pct) {
        return trip(FleetFault::low_soc_return_reserve, in);
      }
      preempted_origin_mode_ =
          (in.mode_cmd != FleetMode::none && in.mode_cmd != FleetMode::t10_rescue_recovery)
              ? in.mode_cmd
              : FleetMode::none;
      if (state_ == FleetState::stage5_p2_preventive) {
        p2_preempted_ = true;
      }
      reserved_site_id_ = 0;
      enter(FleetState::t10_rescue_recovery);
      return build_outputs(in);
    }

    // 3. Automatic Stage 5 P1 urgent preemption over active P2 preventive routine.
    if (state_ == FleetState::stage5_p2_preventive && in.p1_urgent_alert) {
      if (in.vehicle_soc_pct < cfg_.min_vehicle_soc_pct) {
        return trip(FleetFault::low_soc_return_reserve, in);
      }
      if (in.predicted_p1_sla_h <= 0.0 || in.predicted_p1_sla_h > cfg_.max_p1_sla_h) {
        return trip(FleetFault::rescue_fleet_unavailable, in);
      }
      preempted_origin_mode_ =
          (in.mode_cmd == FleetMode::stage5_p2_preventive) ? FleetMode::stage5_p2_preventive : FleetMode::none;
      p2_preempted_ = true;
      enter(FleetState::stage5_p1_urgent);
      return build_outputs(in);
    }

    // 4. Clean abort to idle when mode_cmd == none (except active P1 alert or stranded robot holds active!).
    if (state_ != FleetState::idle && in.mode_cmd == FleetMode::none) {
      const bool hold_active_p1 = (state_ == FleetState::stage5_p1_urgent && in.p1_urgent_alert);
      const bool hold_active_t10 = (state_ == FleetState::t10_rescue_recovery && in.stranded_robot_alert);
      if (!hold_active_p1 && !hold_active_t10) {
        reserved_site_id_ = 0;
        p2_preempted_ = false;
        preempted_origin_mode_ = FleetMode::none;
        enter(FleetState::idle);
        return build_outputs(in);
      }
    }

    // Check current-state invariants BEFORE transition/actuation.
    const FleetFault cur_f = check_state_invariants(state_, in);
    if (cur_f != FleetFault::none) {
      return trip(cur_f, in);
    }

    switch (state_) {
      case FleetState::idle:
        p2_preempted_ = false;
        preempted_origin_mode_ = FleetMode::none;
        if (in.mode_cmd == FleetMode::dispatch_build_site) {
          return try_enter(FleetState::dispatch_build_site, in);
        }
        if (in.mode_cmd == FleetMode::dispatch_replication_kit) {
          return try_enter(FleetState::dispatch_replication_kit, in);
        }
        if (in.mode_cmd == FleetMode::stage5_p2_preventive) {
          if (in.p1_urgent_alert) {
            p2_preempted_ = true;
            preempted_origin_mode_ = FleetMode::stage5_p2_preventive;
            return try_enter(FleetState::stage5_p1_urgent, in);
          }
          return try_enter(FleetState::stage5_p2_preventive, in);
        }
        if (in.mode_cmd == FleetMode::stage5_p1_urgent) {
          return try_enter(FleetState::stage5_p1_urgent, in);
        }
        if (in.mode_cmd == FleetMode::t10_rescue_recovery) {
          return try_enter(FleetState::t10_rescue_recovery, in);
        }
        return build_outputs(in);

      case FleetState::dispatch_build_site:
      case FleetState::dispatch_replication_kit:
        // Atomic single-site reservation: changing site ID mid-build without release trips double-booking!
        if (in.requested_site_id != reserved_site_id_) {
          return trip(FleetFault::machine_double_booking, in);
        }
        if (in.mission_complete) {
          reserved_site_id_ = 0;
          enter(FleetState::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(FleetFault::stage_timeout, in);
        return build_outputs(in);

      case FleetState::stage5_p2_preventive:
        if (in.mission_complete && !in.p1_urgent_alert && !in.stranded_robot_alert) {
          p2_preempted_ = false;
          preempted_origin_mode_ = FleetMode::none;
          enter(FleetState::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(FleetFault::stage_timeout, in);
        return build_outputs(in);

      case FleetState::stage5_p1_urgent:
        if (in.mission_complete && !in.p1_urgent_alert && !in.stranded_robot_alert) {
          p2_preempted_ = false;
          preempted_origin_mode_ = FleetMode::none;
          enter(FleetState::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(FleetFault::stage_timeout, in);
        return build_outputs(in);

      case FleetState::t10_rescue_recovery:
        if (in.mission_complete && !in.stranded_robot_alert) {
          p2_preempted_ = false;
          preempted_origin_mode_ = FleetMode::none;
          enter(FleetState::idle);
          return build_outputs(in);
        }
        if (timed_out(dt_s)) return trip(FleetFault::stage_timeout, in);
        return build_outputs(in);

      case FleetState::safe_hold:
        return build_outputs(in);
    }
    return build_outputs(in);
  }

 private:
  static bool finite_pos(double v) { return std::isfinite(v) && v > 0.0; }
  static bool finite_nonneg(double v) { return std::isfinite(v) && v >= 0.0; }

  static bool is_valid_mode(FleetMode m) {
    return static_cast<std::uint8_t>(m) <= static_cast<std::uint8_t>(FleetMode::t10_rescue_recovery);
  }

  static FleetMode mode_for_state(FleetState st) {
    switch (st) {
      case FleetState::dispatch_build_site: return FleetMode::dispatch_build_site;
      case FleetState::dispatch_replication_kit: return FleetMode::dispatch_replication_kit;
      case FleetState::stage5_p2_preventive: return FleetMode::stage5_p2_preventive;
      case FleetState::stage5_p1_urgent: return FleetMode::stage5_p1_urgent;
      case FleetState::t10_rescue_recovery: return FleetMode::t10_rescue_recovery;
      case FleetState::idle:
      case FleetState::safe_hold:
        return FleetMode::none;
    }
    return FleetMode::none;
  }

  static bool is_valid_config(const FleetConfig& c) {
    return finite_pos(c.max_pod_gross_t) && c.max_pod_gross_t <= 25.0 &&
           finite_pos(c.min_vehicle_soc_pct) && c.min_vehicle_soc_pct <= 80.0 &&
           finite_pos(c.max_crane_wind_mps) && c.max_crane_wind_mps <= 25.0 &&
           finite_pos(c.min_crucible_buffer_mwh) && finite_pos(c.max_p1_sla_h) &&
           finite_pos(c.stage_timeout_s);
  }

  static bool is_valid_inputs(const FleetInputs& in, double dt_s) {
    return is_valid_mode(in.mode_cmd) && finite_pos(dt_s) &&
           finite_nonneg(in.pod_gross_mass_t) && in.pod_gross_mass_t <= 100.0 &&
           finite_nonneg(in.vehicle_soc_pct) && in.vehicle_soc_pct <= 100.0 &&
           finite_nonneg(in.thermal_buffer_mwh) && in.thermal_buffer_mwh <= 200.0 &&
           finite_nonneg(in.wind_gust_mps) && in.wind_gust_mps <= 100.0 &&
           finite_nonneg(in.predicted_p1_sla_h) && in.predicted_p1_sla_h <= 100.0;
  }

  FleetFault check_state_invariants(FleetState st, const FleetInputs& in) const {
    if (st == FleetState::dispatch_build_site || st == FleetState::dispatch_replication_kit) {
      if (in.requested_site_id == 0 || in.machine_already_reserved_elsewhere) {
        return FleetFault::machine_double_booking;
      }
      if (in.pod_gross_mass_t <= 0.0 || in.pod_gross_mass_t > cfg_.max_pod_gross_t) {
        return FleetFault::pod_overweight_limit;
      }
      if (in.vehicle_soc_pct < cfg_.min_vehicle_soc_pct) {
        return FleetFault::low_soc_return_reserve;
      }
    }
    if (st == FleetState::stage5_p2_preventive || st == FleetState::stage5_p1_urgent) {
      if (in.vehicle_soc_pct < cfg_.min_vehicle_soc_pct) {
        return FleetFault::low_soc_return_reserve;
      }
      if (st == FleetState::stage5_p1_urgent &&
          (in.predicted_p1_sla_h <= 0.0 || in.predicted_p1_sla_h > cfg_.max_p1_sla_h)) {
        return FleetFault::rescue_fleet_unavailable;
      }
    }
    if (st == FleetState::t10_rescue_recovery) {
      if (in.available_rescue_vans < 1) {
        return FleetFault::rescue_fleet_unavailable;
      }
      if (in.vehicle_soc_pct < cfg_.min_vehicle_soc_pct) {
        return FleetFault::low_soc_return_reserve;
      }
    }
    return FleetFault::none;
  }

  FleetOutputs try_enter(FleetState next, const FleetInputs& in) {
    const FleetFault f = check_state_invariants(next, in);
    if (f != FleetFault::none) return trip(f, in);
    if (next == FleetState::dispatch_build_site || next == FleetState::dispatch_replication_kit) {
      reserved_site_id_ = in.requested_site_id;
    } else {
      reserved_site_id_ = 0;
    }
    enter(next);
    return build_outputs(in);
  }

  void enter(FleetState next) {
    state_ = next;
    stage_elapsed_s_ = 0.0;
  }

  bool timed_out(double dt_s) {
    stage_elapsed_s_ += dt_s;
    return stage_elapsed_s_ >= cfg_.stage_timeout_s;
  }

  FleetOutputs trip(FleetFault f, const FleetInputs& in) {
    state_ = FleetState::safe_hold;
    fault_ = f;
    reserved_site_id_ = 0;
    p2_preempted_ = false;
    preempted_origin_mode_ = FleetMode::none;
    stage_elapsed_s_ = 0.0;
    return build_outputs(in);
  }

  FleetOutputs build_outputs(const FleetInputs& in) const {
    FleetOutputs out{};
    out.state = state_;
    out.fault = fault_;
    out.active_site_reservation_id = reserved_site_id_;
    const bool high_wind = in.wind_gust_mps > cfg_.max_crane_wind_mps;
    if (high_wind) {
      out.mset_storm_recall_cmd = true;
    }
    if (state_ == FleetState::safe_hold) {
      return out;
    }
    if (state_ == FleetState::dispatch_build_site && reserved_site_id_ > 0 &&
        !in.machine_already_reserved_elsewhere && in.pod_gross_mass_t > 0.0 &&
        in.pod_gross_mass_t <= cfg_.max_pod_gross_t && in.vehicle_soc_pct >= cfg_.min_vehicle_soc_pct) {
      out.pod_dispatch_enable = true;
      // Exterior M-SET crane disabled whenever wind > 12 m/s, while indoor M-SERVE remains authorized!
      out.mset_exterior_dispatch_enable = !high_wind;
      out.mserve_indoor_dispatch_enable = true;
    } else if (state_ == FleetState::dispatch_replication_kit && reserved_site_id_ > 0 &&
               !in.machine_already_reserved_elsewhere && in.pod_gross_mass_t > 0.0 &&
               in.pod_gross_mass_t <= cfg_.max_pod_gross_t && in.vehicle_soc_pct >= cfg_.min_vehicle_soc_pct) {
      out.pod_dispatch_enable = true;
      out.replication_fab_enable = true;
    } else if (state_ == FleetState::stage5_p2_preventive && in.vehicle_soc_pct >= cfg_.min_vehicle_soc_pct) {
      out.mserve_indoor_dispatch_enable = true;
      out.p2_preventive_enable = true;
    } else if (state_ == FleetState::stage5_p1_urgent && in.vehicle_soc_pct >= cfg_.min_vehicle_soc_pct &&
               in.predicted_p1_sla_h > 0.0 && in.predicted_p1_sla_h <= cfg_.max_p1_sla_h) {
      out.mserve_indoor_dispatch_enable = true;
      out.p1_urgent_dispatch_enable = true;
      out.p2_preempted_for_p1 = p2_preempted_;
    } else if (state_ == FleetState::t10_rescue_recovery && in.available_rescue_vans >= 1 &&
               in.vehicle_soc_pct >= cfg_.min_vehicle_soc_pct) {
      out.t10_rescue_van_dispatch_enable = true;
      out.p2_preempted_for_p1 = p2_preempted_;
    }
    return out;
  }

  FleetConfig cfg_{};
  FleetState state_ = FleetState::idle;
  FleetFault fault_ = FleetFault::none;
  std::uint32_t reserved_site_id_ = 0;
  double stage_elapsed_s_ = 0.0;
  bool prev_reset_cmd_ = false;
  bool p2_preempted_ = false;
  FleetMode preempted_origin_mode_ = FleetMode::none;
};

}  // namespace acms_v2

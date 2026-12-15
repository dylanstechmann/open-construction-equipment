// SPDX-License-Identifier: Apache-2.0
// SIMULATION-ONLY, non-safety-rated host reference for the ACMS-V2 Rig 4 M-SERVE
// holonomic prototype and 2.70 x 1.50 m structural service spine mock-bay sequencer.
// Hardwired E-stop, bay SSCB physical disconnect, fire-shutter mechanical fusible link,
// high-pressure jetter relief valve, and mechanical tow brake-release pin remain the
// sole protective safeguards per ADR-0002. Zero MCU or physical I/O.
#ifndef OCE_ACMS_V2_RIG4_SPINE_MAINTENANCE_HPP
#define OCE_ACMS_V2_RIG4_SPINE_MAINTENANCE_HPP

#include <cmath>
#include <stdexcept>

namespace oce::acms_v2 {

enum class Rig4Mission {
  cartridge_swap,
  drain_jetter,
  t10_tow_recovery
};

enum class Rig4State {
  idle,
  nav_approach,
  outrigger_deploy_preload,
  prove_dead_loto,
  shutter_open,
  manifold_unlock,
  cartridge_extract_insert,
  manifold_lock,
  post_swap_commission,
  shutter_close,
  outrigger_retract,
  drain_hose_couple,
  drain_jetter_active,
  drain_depressurize_uncouple,
  t10_hitch_and_release,
  t10_tow_active,
  complete,
  fault
};

enum class Rig4Fault {
  none,
  estop,
  aisle_obstacle_contact,
  invalid_telemetry,
  cartridge_overload,
  wheel_outrigger_interlock,
  outrigger_preload_lost,
  carriage_not_stowed,
  live_bus_voltage_present,
  fire_shutter_jam,
  manifold_cam_overload,
  commission_failed,
  jetter_hose_uncoupled,
  jetter_overpressure,
  tow_traction_or_timeout,
  stage_timeout
};

struct Rig4Config {
  double heavy_cartridge_threshold_kg{50.0};
  double max_cartridge_mass_kg{250.0};
  double min_outrigger_preload_n{300.0};
  double outrigger_clear_threshold_n{20.0};
  double max_stowed_carriage_m{0.15};
  double max_prove_dead_v{1.0};
  double max_cam_force_n{120.0};
  double max_sscb_trip_us{50.0};
  double min_insulation_mohm{100.0};
  double max_pe_resistance_ohm{0.10};
  double max_proof_drop_kpa{1.0};
  double max_jetter_pressure_mpa{18.0};
  double safe_depressurized_mpa{0.10};
  double min_drain_flow_pct{95.0};
  double max_tow_duration_s{600.0};
  double stage_timeout_s{120.0};
};

// Every permissive defaults to unsafe so unwired inputs fail closed.
struct Rig4Inputs {
  bool estop_released{false};
  bool aisle_bumpers_clear{false};
  bool start_request{false};
  bool reset_request{false};
  Rig4Mission mission{Rig4Mission::cartridge_swap};
  bool arrived_at_bay{false};
  bool outriggers_deployed{false};
  bool outriggers_stowed{false};
  bool bay_sscb_open_verified{false};
  bool shutter_open_confirmed{false};
  bool shutter_closed_confirmed{false};
  bool shutter_jammed{false};
  bool manifold_unlocked{false};
  bool manifold_locked{false};
  bool cartridge_swap_complete{false};
  bool commission_measurements_ready{false};
  bool drain_hose_coupled{false};
  bool tow_hitch_locked{false};
  bool tow_brake_released{false};
  bool tow_arrived_safe_dock{false};
  double wheel_speed_mps{std::nan("")};
  double cartridge_mass_kg{std::nan("")};
  double carriage_extension_m{std::nan("")};
  double outrigger_left_load_n{std::nan("")};
  double outrigger_right_load_n{std::nan("")};
  double residual_bus_v{std::nan("")};
  double cam_force_n{std::nan("")};
  double sscb_trip_us{std::nan("")};
  double insulation_mohm{std::nan("")};
  double pe_resistance_ohm{std::nan("")};
  double proof_drop_kpa{std::nan("")};
  double jetter_pressure_mpa{std::nan("")};
  double drain_flow_restored_pct{std::nan("")};
};

struct Rig4Outputs {
  Rig4State state{Rig4State::fault};
  Rig4Fault fault{Rig4Fault::invalid_telemetry};
  bool wheel_drive_enable{false};
  bool wheel_brake_engage{true};
  bool outrigger_deploy_cmd{false};
  bool outrigger_retract_cmd{false};
  bool bay_sscb_open_cmd{true};
  bool bay_sscb_close_cmd{false};
  bool shutter_open_cmd{false};
  bool shutter_close_cmd{false};
  bool manifold_cam_enable{false};
  bool carriage_extend_enable{false};
  bool jetter_pump_enable{false};
  bool tow_winch_enable{false};
  bool mission_record_ready{false};
};

class Rig4SpineController final {
 public:
  explicit Rig4SpineController(Rig4Config cfg = {}) : cfg_(cfg) {
    if (!finite_pos(cfg_.heavy_cartridge_threshold_kg) || !finite_pos(cfg_.max_cartridge_mass_kg) ||
        !finite_pos(cfg_.min_outrigger_preload_n) || !finite_pos(cfg_.outrigger_clear_threshold_n) ||
        !finite_pos(cfg_.max_stowed_carriage_m) || !finite_pos(cfg_.max_prove_dead_v) ||
        !finite_pos(cfg_.max_cam_force_n) || !finite_pos(cfg_.max_sscb_trip_us) ||
        !finite_pos(cfg_.min_insulation_mohm) || !finite_pos(cfg_.max_pe_resistance_ohm) ||
        !finite_pos(cfg_.max_proof_drop_kpa) || !finite_pos(cfg_.max_jetter_pressure_mpa) ||
        !finite_pos(cfg_.safe_depressurized_mpa) || !finite_pos(cfg_.min_drain_flow_pct) ||
        !finite_pos(cfg_.max_tow_duration_s) || !finite_pos(cfg_.stage_timeout_s)) {
      throw std::invalid_argument("Rig4Config parameters must be finite and strictly positive");
    }
    if (cfg_.heavy_cartridge_threshold_kg >= cfg_.max_cartridge_mass_kg) {
      throw std::invalid_argument("heavy_cartridge_threshold_kg must be < max_cartridge_mass_kg");
    }
    if (cfg_.outrigger_clear_threshold_n >= cfg_.min_outrigger_preload_n) {
      throw std::invalid_argument("outrigger_clear_threshold_n must be < min_outrigger_preload_n");
    }
    if (cfg_.min_drain_flow_pct > 100.0) {
      throw std::invalid_argument("min_drain_flow_pct must be <= 100.0");
    }
    if (cfg_.safe_depressurized_mpa >= cfg_.max_jetter_pressure_mpa) {
      throw std::invalid_argument("safe_depressurized_mpa must be < max_jetter_pressure_mpa");
    }
  }

  Rig4State state() const noexcept { return state_; }
  Rig4Fault fault() const noexcept { return fault_; }

  Rig4Outputs step(const Rig4Inputs& in, double dt_s) noexcept {
    if (!std::isfinite(dt_s) || dt_s <= 0.0) {
      return trip(Rig4Fault::invalid_telemetry, in);
    }
    if (!in.estop_released) {
      return trip(Rig4Fault::estop, in);
    }
    if (!in.aisle_bumpers_clear) {
      return trip(Rig4Fault::aisle_obstacle_contact, in);
    }
    if (!telemetry_valid(in)) {
      return trip(Rig4Fault::invalid_telemetry, in);
    }
    if (in.cartridge_mass_kg > cfg_.max_cartridge_mass_kg) {
      return trip(Rig4Fault::cartridge_overload, in);
    }
    if (in.shutter_jammed) {
      return trip(Rig4Fault::fire_shutter_jam, in);
    }
    if (in.cam_force_n > cfg_.max_cam_force_n) {
      return trip(Rig4Fault::manifold_cam_overload, in);
    }
    if (in.jetter_pressure_mpa > cfg_.max_jetter_pressure_mpa) {
      return trip(Rig4Fault::jetter_overpressure, in);
    }
    if (!in.drain_hose_coupled && in.jetter_pressure_mpa > cfg_.safe_depressurized_mpa) {
      return trip(Rig4Fault::jetter_hose_uncoupled, in);
    }

    const bool outrigger_loaded_or_down = is_outrigger_down(in);
    if (outrigger_loaded_or_down && in.wheel_speed_mps > 0.01) {
      return trip(Rig4Fault::wheel_outrigger_interlock, in);
    }

    const bool both_preloaded = is_both_preloaded(in);
    if (in.cartridge_mass_kg > cfg_.heavy_cartridge_threshold_kg &&
        in.carriage_extension_m > cfg_.max_stowed_carriage_m && !both_preloaded) {
      return trip(Rig4Fault::outrigger_preload_lost, in);
    }

    if (state_ == Rig4State::fault) {
      if (in.reset_request && !in.start_request) {
        state_ = Rig4State::idle;
        fault_ = Rig4Fault::none;
        stage_elapsed_s_ = 0.0;
        commission_passed_ = false;
      }
      return build_outputs(in);
    }

    // Re-check current-state invariants before advancing
    const Rig4Fault cur_fault = check_state_invariants(state_, in);
    if (cur_fault != Rig4Fault::none) {
      return trip(cur_fault, in);
    }

    switch (state_) {
      case Rig4State::idle:
        if (in.start_request) {
          active_mission_ = in.mission;
          commission_passed_ = false;
          const Rig4State next =
              (active_mission_ == Rig4Mission::t10_tow_recovery) ? Rig4State::prove_dead_loto : Rig4State::nav_approach;
          const Rig4Fault f = check_state_invariants(next, in);
          if (f != Rig4Fault::none) return trip(f, in);
          enter(next);
        }
        return build_outputs(in);

      case Rig4State::nav_approach:
        if (in.arrived_at_bay && in.wheel_speed_mps <= 0.01) {
          enter(Rig4State::outrigger_deploy_preload);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::outrigger_deploy_preload:
        if (both_preloaded) {
          if (active_mission_ == Rig4Mission::drain_jetter) {
            enter(Rig4State::drain_hose_couple);
          } else {
            enter(Rig4State::prove_dead_loto);
          }
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::prove_dead_loto:
        if (in.bay_sscb_open_verified && in.residual_bus_v <= cfg_.max_prove_dead_v) {
          const Rig4State next =
              (active_mission_ == Rig4Mission::t10_tow_recovery) ? Rig4State::t10_hitch_and_release : Rig4State::shutter_open;
          const Rig4Fault f = check_state_invariants(next, in);
          if (f != Rig4Fault::none) return trip(f, in);
          enter(next);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::live_bus_voltage_present, in);
        return build_outputs(in);

      case Rig4State::shutter_open:
        if (in.shutter_open_confirmed) {
          enter(Rig4State::manifold_unlock);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::manifold_unlock:
        if (in.manifold_unlocked) {
          enter(Rig4State::cartridge_extract_insert);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::cartridge_extract_insert:
        if (in.cartridge_swap_complete) {
          enter(Rig4State::manifold_lock);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::manifold_lock:
        if (in.manifold_locked) {
          enter(Rig4State::post_swap_commission);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::post_swap_commission:
        if (in.commission_measurements_ready) {
          const bool ok = (in.sscb_trip_us > 0.0 && in.sscb_trip_us <= cfg_.max_sscb_trip_us) &&
                          (in.insulation_mohm >= cfg_.min_insulation_mohm) &&
                          (in.pe_resistance_ohm > 0.0 && in.pe_resistance_ohm <= cfg_.max_pe_resistance_ohm) &&
                          (in.proof_drop_kpa <= cfg_.max_proof_drop_kpa);
          if (!ok) {
            return trip(Rig4Fault::commission_failed, in);
          }
          const Rig4Fault f = check_state_invariants(Rig4State::shutter_close, in);
          if (f != Rig4Fault::none) return trip(f, in);
          commission_passed_ = true;
          enter(Rig4State::shutter_close);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::shutter_close:
        if (in.shutter_closed_confirmed) {
          const Rig4Fault f = check_state_invariants(Rig4State::outrigger_retract, in);
          if (f != Rig4Fault::none) return trip(f, in);
          enter(Rig4State::outrigger_retract);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::outrigger_retract:
        if (in.outriggers_stowed && !in.outriggers_deployed &&
            in.outrigger_left_load_n <= cfg_.outrigger_clear_threshold_n &&
            in.outrigger_right_load_n <= cfg_.outrigger_clear_threshold_n) {
          enter(Rig4State::complete);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::drain_hose_couple:
        if (in.drain_hose_coupled) {
          enter(Rig4State::drain_jetter_active);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::drain_jetter_active:
        if (!in.drain_hose_coupled) {
          return trip(Rig4Fault::jetter_hose_uncoupled, in);
        }
        if (in.drain_flow_restored_pct >= cfg_.min_drain_flow_pct) {
          enter(Rig4State::drain_depressurize_uncouple);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::drain_depressurize_uncouple:
        if (!in.drain_hose_coupled && in.jetter_pressure_mpa <= cfg_.safe_depressurized_mpa) {
          const Rig4Fault f = check_state_invariants(Rig4State::outrigger_retract, in);
          if (f != Rig4Fault::none) return trip(f, in);
          enter(Rig4State::outrigger_retract);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::stage_timeout, in);
        return build_outputs(in);

      case Rig4State::t10_hitch_and_release:
        if (in.tow_hitch_locked && in.tow_brake_released) {
          const Rig4Fault f = check_state_invariants(Rig4State::t10_tow_active, in);
          if (f != Rig4Fault::none) return trip(f, in);
          enter(Rig4State::t10_tow_active);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.stage_timeout_s)) return trip(Rig4Fault::tow_traction_or_timeout, in);
        return build_outputs(in);

      case Rig4State::t10_tow_active:
        if (in.tow_arrived_safe_dock) {
          enter(Rig4State::complete);
          return build_outputs(in);
        }
        if (timed_out(dt_s, cfg_.max_tow_duration_s)) return trip(Rig4Fault::tow_traction_or_timeout, in);
        return build_outputs(in);

      case Rig4State::complete:
        if (!in.start_request && in.reset_request) {
          enter(Rig4State::idle);
        }
        return build_outputs(in);

      case Rig4State::fault:
        return build_outputs(in);
    }
    return trip(Rig4Fault::invalid_telemetry, in);
  }

 private:
  static bool finite_pos(double v) noexcept { return std::isfinite(v) && v > 0.0; }
  static bool finite_nonneg(double v) noexcept { return std::isfinite(v) && v >= 0.0; }

  static bool telemetry_valid(const Rig4Inputs& in) noexcept {
    return finite_nonneg(in.wheel_speed_mps) && finite_nonneg(in.cartridge_mass_kg) &&
           finite_nonneg(in.carriage_extension_m) && finite_nonneg(in.outrigger_left_load_n) &&
           finite_nonneg(in.outrigger_right_load_n) && finite_nonneg(in.residual_bus_v) &&
           finite_nonneg(in.cam_force_n) && finite_nonneg(in.sscb_trip_us) &&
           finite_nonneg(in.insulation_mohm) && finite_nonneg(in.pe_resistance_ohm) &&
           finite_nonneg(in.proof_drop_kpa) && finite_nonneg(in.jetter_pressure_mpa) &&
           finite_nonneg(in.drain_flow_restored_pct) && (in.drain_flow_restored_pct <= 100.0);
  }

  bool is_outrigger_down(const Rig4Inputs& in) const noexcept {
    return in.outriggers_deployed || !in.outriggers_stowed ||
           in.outrigger_left_load_n > cfg_.outrigger_clear_threshold_n ||
           in.outrigger_right_load_n > cfg_.outrigger_clear_threshold_n;
  }

  bool is_both_preloaded(const Rig4Inputs& in) const noexcept {
    return in.outriggers_deployed &&
           in.outrigger_left_load_n >= cfg_.min_outrigger_preload_n &&
           in.outrigger_right_load_n >= cfg_.min_outrigger_preload_n;
  }

  Rig4Fault check_state_invariants(Rig4State s, const Rig4Inputs& in) const noexcept {
    const bool out_down = is_outrigger_down(in);
    const bool preloaded = is_both_preloaded(in);
    const bool stowed_carriage = in.carriage_extension_m <= cfg_.max_stowed_carriage_m;
    const bool prove_dead_ok = in.bay_sscb_open_verified && (in.residual_bus_v <= cfg_.max_prove_dead_v);

    if (s == Rig4State::nav_approach || s == Rig4State::t10_hitch_and_release || s == Rig4State::t10_tow_active) {
      if (out_down) return Rig4Fault::wheel_outrigger_interlock;
      if (!stowed_carriage) return Rig4Fault::carriage_not_stowed;
    }
    if (s == Rig4State::t10_hitch_and_release || s == Rig4State::t10_tow_active) {
      if (!prove_dead_ok) return Rig4Fault::live_bus_voltage_present;
    }
    if (s == Rig4State::t10_tow_active && (!in.tow_hitch_locked || !in.tow_brake_released)) {
      return Rig4Fault::tow_traction_or_timeout;
    }
    if (s == Rig4State::prove_dead_loto && active_mission_ == Rig4Mission::cartridge_swap && !preloaded) {
      return Rig4Fault::outrigger_preload_lost;
    }
    if (s == Rig4State::shutter_open || s == Rig4State::manifold_unlock ||
        s == Rig4State::cartridge_extract_insert || s == Rig4State::manifold_lock ||
        s == Rig4State::post_swap_commission) {
      if (!prove_dead_ok) return Rig4Fault::live_bus_voltage_present;
      if (!preloaded) return Rig4Fault::outrigger_preload_lost;
    }
    if (s == Rig4State::post_swap_commission && !in.manifold_locked) {
      return Rig4Fault::commission_failed;
    }
    if (s == Rig4State::shutter_close) {
      if (!preloaded) return Rig4Fault::outrigger_preload_lost;
      if (!stowed_carriage) return Rig4Fault::carriage_not_stowed;
    }
    if (s == Rig4State::outrigger_retract) {
      if (!stowed_carriage) return Rig4Fault::carriage_not_stowed;
      if (in.drain_hose_coupled || in.jetter_pressure_mpa > cfg_.safe_depressurized_mpa) {
        return Rig4Fault::jetter_hose_uncoupled;
      }
    }
    if (s == Rig4State::drain_hose_couple || s == Rig4State::drain_jetter_active ||
        s == Rig4State::drain_depressurize_uncouple) {
      if (!preloaded) return Rig4Fault::outrigger_preload_lost;
    }
    return Rig4Fault::none;
  }

  void enter(Rig4State next) noexcept {
    state_ = next;
    stage_elapsed_s_ = 0.0;
  }

  bool timed_out(double dt_s, double limit_s) noexcept {
    stage_elapsed_s_ += dt_s;
    return stage_elapsed_s_ > limit_s;
  }

  Rig4Outputs trip(Rig4Fault f, const Rig4Inputs& in) noexcept {
    state_ = Rig4State::fault;
    fault_ = f;
    commission_passed_ = false;
    return build_outputs(in);
  }

  Rig4Outputs build_outputs(const Rig4Inputs& in) const noexcept {
    Rig4Outputs out{};
    out.state = state_;
    out.fault = fault_;
    const bool out_down = is_outrigger_down(in);
    const bool preloaded = is_both_preloaded(in);
    const bool stowed_carriage = std::isfinite(in.carriage_extension_m) &&
                                 (in.carriage_extension_m <= cfg_.max_stowed_carriage_m);
    const bool wheels_stopped = std::isfinite(in.wheel_speed_mps) && (in.wheel_speed_mps <= 0.01);

    const bool can_drive_nav = (state_ == Rig4State::nav_approach) && !out_down && stowed_carriage;
    const bool can_drive_tow =
        (state_ == Rig4State::t10_tow_active) && !out_down && stowed_carriage &&
        in.tow_hitch_locked && in.tow_brake_released;
    out.wheel_drive_enable = can_drive_nav || can_drive_tow;
    out.wheel_brake_engage = !out.wheel_drive_enable;
    out.outrigger_deploy_cmd = (state_ == Rig4State::outrigger_deploy_preload) && wheels_stopped;
    out.outrigger_retract_cmd = (state_ == Rig4State::outrigger_retract) && stowed_carriage;

    // SSCB re-close strictly requires commissioning PASS + manifold locked + fire shutter CLOSED!
    const bool allow_sscb_close =
        commission_passed_ && in.manifold_locked && in.shutter_closed_confirmed &&
        (state_ == Rig4State::outrigger_retract || state_ == Rig4State::complete);
    out.bay_sscb_close_cmd = allow_sscb_close;
    out.bay_sscb_open_cmd = !allow_sscb_close;

    out.shutter_open_cmd = (state_ == Rig4State::shutter_open) && preloaded;
    out.shutter_close_cmd = (state_ == Rig4State::shutter_close) && preloaded && stowed_carriage;
    out.manifold_cam_enable =
        (state_ == Rig4State::manifold_unlock || state_ == Rig4State::manifold_lock) && preloaded;
    out.carriage_extend_enable = (state_ == Rig4State::cartridge_extract_insert) && preloaded;
    out.jetter_pump_enable =
        (state_ == Rig4State::drain_jetter_active) && preloaded && in.drain_hose_coupled;
    out.tow_winch_enable = can_drive_tow;
    out.mission_record_ready = (state_ == Rig4State::complete);
    return out;
  }

  Rig4Config cfg_{};
  Rig4Mission active_mission_{Rig4Mission::cartridge_swap};
  Rig4State state_{Rig4State::idle};
  Rig4Fault fault_{Rig4Fault::none};
  double stage_elapsed_s_{0.0};
  bool commission_passed_{false};
};

}  // namespace oce::acms_v2

#endif

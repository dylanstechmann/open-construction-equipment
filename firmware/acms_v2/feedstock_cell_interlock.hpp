// SPDX-License-Identifier: Apache-2.0
// NON-SAFETY-RATED ACMS-V2 Stage 1-3 Solar Feedstock Cells Process Interlock.
// Concept orchestration logic only; independent hardwired thermal cutoffs, relief
// valves, LEL gas relays, and moisture detectors are primary safeguards per ADR-0002.
// Zero physical validation performed.

#pragma once

#include <cmath>
#include <cstdint>

namespace acms_v2 {

enum class CellId : std::uint8_t {
  c1_calciner = 1,
  c2_steel_pt = 2,
  c3_al_glazing = 3,
  c4_polymer_epdm = 4,
  c5_mep_hub = 5,
};

enum class CellState : std::uint8_t {
  idle = 0,
  precheck = 1,
  running = 2,
  furnace_hold_shed = 3,
  safe_hold = 4,
};

enum class CellFault : std::uint8_t {
  none = 0,
  estop_active = 1,
  invalid_telemetry = 2,
  c1_overtemp_or_drum_stall = 3,
  c1_baghouse_dp_high = 4,
  molten_wet_scrap_hazard = 5,
  furnace_coolant_loss = 6,
  c2_strand_proof_failed = 7,
  c4_extruder_overpressure_or_temp = 8,
  c5_r290_overcharge_or_lel = 9,
};

enum class PtGradeRoute : std::uint8_t {
  none = 0,
  grade_1860_mpa = 1,
  grade_1450_derate = 2,
  quarantine_scrap = 3,
};

struct FeedstockCellConfig {
  double c1_max_temp_c = 900.0;
  double c1_min_drum_rpm = 1.5;
  double c1_max_baghouse_dp_kpa = 2.5;
  double molten_max_moisture_pct = 0.10;
  double min_coolant_lpm = 20.0;
  double c2_max_temp_c = 1650.0;
  double c2_oes_1860_min_c = 0.78;
  double c2_oes_1860_max_c = 0.85;
  double c2_oes_1450_min_c = 0.55;
  double c2_min_proof_1860_mpa = 1395.0;
  double c2_min_proof_1450_mpa = 1087.5;
  double c3_max_temp_c = 1450.0;
  double c4_max_pressure_mpa = 35.0;
  double c4_max_temp_c = 280.0;
  double c5_max_r290_charge_g = 150.0;
  double c5_max_lel_pct = 10.0;
  double low_buffer_shed_soc_pct = 20.0;
};

struct FeedstockCellInputs {
  CellId cell_id = CellId::c1_calciner;
  bool estop_clear = true;
  bool run_cmd = false;
  bool reset_cmd = false;

  double solar_buffer_soc_pct = 65.0;
  double process_temp_c = 780.0;
  double drum_rpm = 4.0;
  double baghouse_dp_kpa = 1.2;
  double scrap_moisture_pct = 0.03;
  double coolant_flow_lpm = 35.0;
  double oes_carbon_pct = 0.81;
  double strand_proof_mpa = 1420.0;
  double extruder_pressure_mpa = 18.0;
  double r290_charge_g = 0.0;
  double lel_gas_pct = 0.0;
};

struct FeedstockCellOutputs {
  CellState state = CellState::idle;
  CellFault fault = CellFault::none;
  bool heater_or_furnace_enable = false;
  bool feed_charge_enable = false;
  bool r290_fill_enable = false;
  bool exhaust_purge_cmd = false;
  bool load_shed_noncritical = false;
  bool furnace_hold_protected = false;
  PtGradeRoute pt_grade_route = PtGradeRoute::none;
};

class FeedstockCellInterlock {
 public:
  explicit FeedstockCellInterlock(
      CellId bound_cell,
      const FeedstockCellConfig& cfg = FeedstockCellConfig{})
      : bound_cell_(bound_cell), cfg_(cfg) {
    if (!is_valid_cell_id(bound_cell_) || !is_valid_config(cfg_)) {
      state_ = CellState::safe_hold;
      fault_ = CellFault::invalid_telemetry;
    }
  }

  CellId bound_cell() const { return bound_cell_; }
  CellState state() const { return state_; }
  CellFault fault() const { return fault_; }

  FeedstockCellOutputs step(const FeedstockCellInputs& in, double dt_s) {
    // Rising-edge reset latch prevents stuck-high reset_cmd from auto-clearing faults.
    const bool reset_edge = in.reset_cmd && !prev_reset_cmd_;
    prev_reset_cmd_ = in.reset_cmd;

    // On C5, latch forced flammable R290 exhaust purge whenever charge/LEL exceeds limits or sensor fails.
    if (bound_cell_ == CellId::c5_mep_hub && c5_purge_hazard(in)) {
      gas_purge_latched_ = true;
    }

    if (!is_valid_cell_id(bound_cell_) || !is_valid_config(cfg_)) {
      return trip(CellFault::invalid_telemetry, in);
    }
    if (!in.estop_clear) {
      return trip(CellFault::estop_active, in);
    }
    if (!is_valid_inputs(in, dt_s) || in.cell_id != bound_cell_) {
      return trip(CellFault::invalid_telemetry, in);
    }

    if (state_ == CellState::safe_hold) {
      if (reset_edge && !in.run_cmd && check_cell_safety(in, false) == CellFault::none &&
          !(bound_cell_ == CellId::c5_mep_hub && c5_purge_hazard(in))) {
        fault_ = CellFault::none;
        gas_purge_latched_ = false;
        state_ = CellState::idle;
      }
      return build_outputs(in);
    }

    if (!in.run_cmd) {
      // Even in idle, enforce C5 LEL gas exhaust purge and molten coolant monitoring.
      const CellFault idle_f = check_cell_safety(in, false);
      if (idle_f != CellFault::none) return trip(idle_f, in);
      state_ = CellState::idle;
      return build_outputs(in);
    }

    // Determine candidate next state BEFORE safety verification so 1-tick bypasses on entry to running are impossible.
    const bool low_soc = in.solar_buffer_soc_pct < cfg_.low_buffer_shed_soc_pct;
    const bool is_molten = (bound_cell_ == CellId::c2_steel_pt || bound_cell_ == CellId::c3_al_glazing);
    CellState next_state = state_;
    if (low_soc) {
      if (is_molten && (state_ == CellState::precheck || state_ == CellState::running ||
                        state_ == CellState::furnace_hold_shed)) {
        next_state = CellState::furnace_hold_shed;
      } else {
        // Non-critical cells shed to idle; cold molten cells in idle must NOT skip precheck under low SOC.
        next_state = CellState::idle;
      }
    } else if (state_ == CellState::idle || state_ == CellState::furnace_hold_shed) {
      // Both cold start and recovery from furnace_hold_shed MUST pass through precheck before running.
      next_state = CellState::precheck;
    } else {
      next_state = CellState::running;
    }

    const CellFault f = check_cell_safety(in, next_state == CellState::running);
    if (f != CellFault::none) {
      return trip(f, in);
    }

    state_ = next_state;
    return build_outputs(in);
  }

 private:
  static bool finite_pos(double v) { return std::isfinite(v) && v > 0.0; }
  static bool finite_nonneg(double v) { return std::isfinite(v) && v >= 0.0; }

  static bool is_valid_cell_id(CellId id) {
    const auto v = static_cast<std::uint8_t>(id);
    return v >= static_cast<std::uint8_t>(CellId::c1_calciner) &&
           v <= static_cast<std::uint8_t>(CellId::c5_mep_hub);
  }

  bool c5_purge_hazard(const FeedstockCellInputs& in) const {
    return !is_valid_config(cfg_) || !std::isfinite(in.lel_gas_pct) || !std::isfinite(in.r290_charge_g) ||
           in.lel_gas_pct < 0.0 || in.r290_charge_g < 0.0 ||
           in.lel_gas_pct > cfg_.c5_max_lel_pct || in.r290_charge_g > cfg_.c5_max_r290_charge_g;
  }

  static bool is_valid_config(const FeedstockCellConfig& c) {
    return finite_pos(c.c1_max_temp_c) && finite_pos(c.c1_min_drum_rpm) && finite_pos(c.c1_max_baghouse_dp_kpa) &&
           finite_pos(c.molten_max_moisture_pct) && c.molten_max_moisture_pct <= 100.0 &&
           finite_pos(c.min_coolant_lpm) && finite_pos(c.c2_max_temp_c) &&
           finite_pos(c.c2_oes_1450_min_c) && c.c2_oes_1450_min_c < c.c2_oes_1860_min_c &&
           c.c2_oes_1860_min_c < c.c2_oes_1860_max_c && c.c2_oes_1860_max_c <= 10.0 &&
           finite_pos(c.c2_min_proof_1450_mpa) && finite_pos(c.c2_min_proof_1860_mpa) &&
           c.c2_min_proof_1450_mpa < c.c2_min_proof_1860_mpa &&
           finite_pos(c.c3_max_temp_c) && finite_pos(c.c4_max_pressure_mpa) &&
           finite_pos(c.c4_max_temp_c) && finite_pos(c.c5_max_r290_charge_g) &&
           finite_pos(c.c5_max_lel_pct) && c.c5_max_lel_pct <= 100.0 &&
           finite_pos(c.low_buffer_shed_soc_pct) && c.low_buffer_shed_soc_pct < 100.0;
  }

  static bool is_valid_inputs(const FeedstockCellInputs& in, double dt_s) {
    return is_valid_cell_id(in.cell_id) && finite_pos(dt_s) &&
           finite_nonneg(in.solar_buffer_soc_pct) && in.solar_buffer_soc_pct <= 100.0 &&
           finite_nonneg(in.process_temp_c) && finite_nonneg(in.drum_rpm) && finite_nonneg(in.baghouse_dp_kpa) &&
           finite_nonneg(in.scrap_moisture_pct) && in.scrap_moisture_pct <= 100.0 &&
           finite_nonneg(in.coolant_flow_lpm) && finite_nonneg(in.oes_carbon_pct) && in.oes_carbon_pct <= 10.0 &&
           finite_nonneg(in.strand_proof_mpa) && finite_nonneg(in.extruder_pressure_mpa) &&
           finite_nonneg(in.r290_charge_g) && finite_nonneg(in.lel_gas_pct) && in.lel_gas_pct <= 100.0;
  }

  PtGradeRoute classify_c2_grade(const FeedstockCellInputs& in) const {
    if (in.oes_carbon_pct >= cfg_.c2_oes_1860_min_c && in.oes_carbon_pct <= cfg_.c2_oes_1860_max_c) {
      return PtGradeRoute::grade_1860_mpa;
    }
    if (in.oes_carbon_pct >= cfg_.c2_oes_1450_min_c && in.oes_carbon_pct < cfg_.c2_oes_1860_min_c) {
      return PtGradeRoute::grade_1450_derate;
    }
    return PtGradeRoute::quarantine_scrap;
  }

  bool c2_proof_ok(const FeedstockCellInputs& in, PtGradeRoute rt) const {
    if (rt == PtGradeRoute::grade_1860_mpa) {
      return in.strand_proof_mpa >= cfg_.c2_min_proof_1860_mpa;
    }
    if (rt == PtGradeRoute::grade_1450_derate) {
      return in.strand_proof_mpa >= cfg_.c2_min_proof_1450_mpa;
    }
    return true;
  }

  CellFault check_cell_safety(const FeedstockCellInputs& in, bool check_running_checks) const {
    switch (bound_cell_) {
      case CellId::c1_calciner:
        if (in.process_temp_c > cfg_.c1_max_temp_c) return CellFault::c1_overtemp_or_drum_stall;
        if (in.baghouse_dp_kpa > cfg_.c1_max_baghouse_dp_kpa) return CellFault::c1_baghouse_dp_high;
        if (check_running_checks && in.drum_rpm < cfg_.c1_min_drum_rpm) return CellFault::c1_overtemp_or_drum_stall;
        return CellFault::none;

      case CellId::c2_steel_pt:
        if (in.process_temp_c > cfg_.c2_max_temp_c || in.coolant_flow_lpm < cfg_.min_coolant_lpm) {
          return CellFault::furnace_coolant_loss;
        }
        if (in.scrap_moisture_pct > cfg_.molten_max_moisture_pct) {
          return CellFault::molten_wet_scrap_hazard;
        }
        if (check_running_checks) {
          const PtGradeRoute rt = classify_c2_grade(in);
          if (!c2_proof_ok(in, rt)) {
            return CellFault::c2_strand_proof_failed;
          }
        }
        return CellFault::none;

      case CellId::c3_al_glazing:
        if (in.process_temp_c > cfg_.c3_max_temp_c || in.coolant_flow_lpm < cfg_.min_coolant_lpm) {
          return CellFault::furnace_coolant_loss;
        }
        if (in.scrap_moisture_pct > cfg_.molten_max_moisture_pct) {
          return CellFault::molten_wet_scrap_hazard;
        }
        return CellFault::none;

      case CellId::c4_polymer_epdm:
        if (in.extruder_pressure_mpa > cfg_.c4_max_pressure_mpa || in.process_temp_c > cfg_.c4_max_temp_c) {
          return CellFault::c4_extruder_overpressure_or_temp;
        }
        return CellFault::none;

      case CellId::c5_mep_hub:
        if (in.r290_charge_g > cfg_.c5_max_r290_charge_g || in.lel_gas_pct > cfg_.c5_max_lel_pct) {
          return CellFault::c5_r290_overcharge_or_lel;
        }
        return CellFault::none;
    }
    return CellFault::invalid_telemetry;
  }

  FeedstockCellOutputs trip(CellFault f, const FeedstockCellInputs& in) {
    state_ = CellState::safe_hold;
    fault_ = f;
    if (f == CellFault::c5_r290_overcharge_or_lel && bound_cell_ == CellId::c5_mep_hub) {
      gas_purge_latched_ = true;
    }
    return build_outputs(in);
  }

  FeedstockCellOutputs build_outputs(const FeedstockCellInputs& in) const {
    FeedstockCellOutputs out{};
    out.state = state_;
    out.fault = fault_;
    if (bound_cell_ == CellId::c5_mep_hub && (gas_purge_latched_ || c5_purge_hazard(in))) {
      out.exhaust_purge_cmd = true;
    }
    if (state_ == CellState::safe_hold) {
      return out;
    }
    if (in.solar_buffer_soc_pct < cfg_.low_buffer_shed_soc_pct && in.run_cmd) {
      out.load_shed_noncritical = true;
      if (state_ == CellState::furnace_hold_shed &&
          (bound_cell_ == CellId::c2_steel_pt || bound_cell_ == CellId::c3_al_glazing)) {
        out.furnace_hold_protected = true;
        out.heater_or_furnace_enable = true;
      }
      return out;
    }
    if (state_ == CellState::running) {
      if (bound_cell_ == CellId::c1_calciner) {
        if (in.drum_rpm >= cfg_.c1_min_drum_rpm) {
          out.heater_or_furnace_enable = true;
          out.feed_charge_enable = true;
        }
      } else if (bound_cell_ == CellId::c2_steel_pt) {
        const PtGradeRoute rt = classify_c2_grade(in);
        if (c2_proof_ok(in, rt)) {
          out.pt_grade_route = rt;
          out.heater_or_furnace_enable = true;
          // Refuse charging into PT strander when OES chemistry falls in quarantine band.
          out.feed_charge_enable = (rt != PtGradeRoute::quarantine_scrap) &&
                                   (in.scrap_moisture_pct <= cfg_.molten_max_moisture_pct);
        }
      } else if (bound_cell_ == CellId::c3_al_glazing) {
        out.heater_or_furnace_enable = true;
        out.feed_charge_enable = (in.scrap_moisture_pct <= cfg_.molten_max_moisture_pct);
      } else if (bound_cell_ == CellId::c5_mep_hub) {
        out.r290_fill_enable = (in.r290_charge_g <= cfg_.c5_max_r290_charge_g && in.lel_gas_pct <= cfg_.c5_max_lel_pct);
      } else {
        out.heater_or_furnace_enable = true;
        out.feed_charge_enable = true;
      }
    }
    return out;
  }

  CellId bound_cell_ = CellId::c1_calciner;
  FeedstockCellConfig cfg_{};
  CellState state_ = CellState::idle;
  CellFault fault_ = CellFault::none;
  bool prev_reset_cmd_ = false;
  bool gas_purge_latched_ = false;
};

}  // namespace acms_v2

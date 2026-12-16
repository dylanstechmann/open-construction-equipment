// SPDX-License-Identifier: Apache-2.0
// Strict C++17 host tests for non-safety-rated ACMS-V2 Stage 1-3 solar feedstock cells interlock.

#include "feedstock_cell_interlock.hpp"

#include <iostream>
#include <limits>

using namespace acms_v2;

namespace {

int g_checks = 0;
int g_fails = 0;

void check(bool cond, const char* msg) {
  ++g_checks;
  if (!cond) {
    ++g_fails;
    std::cerr << "FAIL: " << msg << "\n";
  }
}

void test_c1_calciner_interlocks() {
  FeedstockCellInterlock ctl(CellId::c1_calciner);
  FeedstockCellInputs in{};
  in.cell_id = CellId::c1_calciner;
  in.run_cmd = true;
  in.process_temp_c = 780.0;
  in.drum_rpm = 4.0;
  in.baghouse_dp_kpa = 1.4;

  auto o = ctl.step(in, 0.1);
  check(o.state == CellState::precheck && !o.heater_or_furnace_enable, "C1 precheck keeps heater off");
  o = ctl.step(in, 0.1);
  check(o.state == CellState::running && o.heater_or_furnace_enable && o.feed_charge_enable, "C1 runs nominally");

  // Drum zero-speed stall trips immediately
  in.drum_rpm = 0.2;
  o = ctl.step(in, 0.1);
  check(o.state == CellState::safe_hold && o.fault == CellFault::c1_overtemp_or_drum_stall &&
            !o.heater_or_furnace_enable && !o.feed_charge_enable,
        "C1 drum stall trips safe_hold and kills heater/feed");

  // Rising-edge reset + baghouse dP high trip
  in.drum_rpm = 4.0;
  in.run_cmd = false;
  in.reset_cmd = true;
  o = ctl.step(in, 0.1);
  check(o.state == CellState::idle && o.fault == CellFault::none, "C1 resets cleanly on rising edge");

  in.reset_cmd = false;
  in.run_cmd = true;
  in.baghouse_dp_kpa = 3.1;
  o = ctl.step(in, 0.1);
  check(o.state == CellState::safe_hold && o.fault == CellFault::c1_baghouse_dp_high, "C1 baghouse dP trips safe_hold");

  // C-3 regression: 1-tick bypass with drum_rpm=0.0 on precheck -> running MUST trip before enabling heater/feed
  {
    FeedstockCellInterlock c1_stall(CellId::c1_calciner);
    FeedstockCellInputs s{};
    s.cell_id = CellId::c1_calciner;
    s.run_cmd = true;
    s.process_temp_c = 780.0;
    s.drum_rpm = 0.0;
    auto o1 = c1_stall.step(s, 0.1);
    check(o1.state == CellState::precheck && !o1.heater_or_furnace_enable, "C1 precheck tick 1 safe");
    auto o2 = c1_stall.step(s, 0.1);
    check(o2.state == CellState::safe_hold && o2.fault == CellFault::c1_overtemp_or_drum_stall &&
              !o2.heater_or_furnace_enable && !o2.feed_charge_enable,
          "C-3: C1 drum_rpm=0.0 blocked on precheck->running transition (zero 1-tick bypass)");
  }

  // Over-temp > 900 C
  FeedstockCellInterlock ctl2(CellId::c1_calciner);
  in = FeedstockCellInputs{};
  in.cell_id = CellId::c1_calciner;
  in.run_cmd = true;
  in.process_temp_c = 940.0;
  o = ctl2.step(in, 0.1);
  check(o.state == CellState::safe_hold && o.fault == CellFault::c1_overtemp_or_drum_stall, "C1 >900 C trips safe_hold");
}

void test_c2_steel_oes_routing_and_proof() {
  // 1. Nominal 1,860 MPa OES band (0.81% C)
  {
    FeedstockCellInterlock ctl(CellId::c2_steel_pt);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c2_steel_pt;
    in.run_cmd = true;
    in.process_temp_c = 1580.0;
    in.coolant_flow_lpm = 35.0;
    in.scrap_moisture_pct = 0.04;
    in.oes_carbon_pct = 0.81;
    in.strand_proof_mpa = 1420.0;
    ctl.step(in, 0.1);
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::running && o.pt_grade_route == PtGradeRoute::grade_1860_mpa && o.feed_charge_enable,
          "C2 authorizes 1,860 MPa strand when OES in 0.78-0.85% C");

    // Inline tensile proof drop below 1,395 MPa trips fault
    in.strand_proof_mpa = 1280.0;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::c2_strand_proof_failed && !o.feed_charge_enable,
          "C2 low 1,860 MPa tensile proof faults");
  }
  // 2. C-3 regression: 1-tick bypass with strand_proof_mpa=0.0 on precheck -> running MUST trip before routing
  {
    FeedstockCellInterlock ctl(CellId::c2_steel_pt);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c2_steel_pt;
    in.run_cmd = true;
    in.process_temp_c = 1580.0;
    in.coolant_flow_lpm = 35.0;
    in.scrap_moisture_pct = 0.03;
    in.oes_carbon_pct = 0.81;
    in.strand_proof_mpa = 0.0;
    ctl.step(in, 0.1);
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::c2_strand_proof_failed &&
              o.pt_grade_route == PtGradeRoute::none && !o.feed_charge_enable,
          "C-3: C2 0 MPa strand proof blocked on precheck->running transition");
  }
  // 3. C-4 regression: spoofing in.cell_id=c4 cannot clear C2 latched molten coolant/moisture fault
  {
    FeedstockCellInterlock ctl(CellId::c2_steel_pt);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c2_steel_pt;
    in.run_cmd = true;
    in.coolant_flow_lpm = 0.0;
    in.scrap_moisture_pct = 5.0;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::furnace_coolant_loss, "C2 latches coolant fault");
    in.cell_id = CellId::c4_polymer_epdm;
    in.run_cmd = false;
    in.reset_cmd = true;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::invalid_telemetry,
          "C-4: bound CellId mismatch cannot clear C2 fault latch");
  }
  // 4. Honest 1,450 MPa scrap-chemistry derate routing (0.68% C) + quarantine on 0.30% C
  {
    FeedstockCellInterlock ctl(CellId::c2_steel_pt);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c2_steel_pt;
    in.run_cmd = true;
    in.process_temp_c = 1580.0;
    in.coolant_flow_lpm = 35.0;
    in.scrap_moisture_pct = 0.03;
    in.oes_carbon_pct = 0.68;
    in.strand_proof_mpa = 1120.0;
    ctl.step(in, 0.1);
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::running && o.pt_grade_route == PtGradeRoute::grade_1450_derate && o.feed_charge_enable,
          "C2 auto-routes 0.68% C melt to 1,450 MPa derate (never mislabeled 1,860)");

    in.oes_carbon_pct = 0.30;  // Mild scrap -> quarantine!
    o = ctl.step(in, 0.1);
    check(o.pt_grade_route == PtGradeRoute::quarantine_scrap && !o.feed_charge_enable,
          "C2 blocks PT stranding and quarantines out-of-band mild steel scrap");
  }
}

void test_c3_molten_moisture_c4_pressure_c5_r290_and_solar_shedding() {
  // 1. C3 wet scrap steam-explosion interlock (>0.10% moisture) & coolant loss
  {
    FeedstockCellInterlock ctl(CellId::c3_al_glazing);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c3_al_glazing;
    in.run_cmd = true;
    in.process_temp_c = 720.0;
    in.coolant_flow_lpm = 30.0;
    in.scrap_moisture_pct = 0.25;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::molten_wet_scrap_hazard && !o.feed_charge_enable,
          "C3 wet scrap >0.10% immediately blocks furnace charging");
  }
  {
    FeedstockCellInterlock ctl(CellId::c3_al_glazing);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c3_al_glazing;
    in.run_cmd = true;
    in.process_temp_c = 720.0;
    in.coolant_flow_lpm = 8.0;
    in.scrap_moisture_pct = 0.02;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::furnace_coolant_loss && !o.heater_or_furnace_enable,
          "C3 coolant loss cuts furnace power immediately");
  }
  // 2. C4 polymer extruder over-pressure
  {
    FeedstockCellInterlock ctl(CellId::c4_polymer_epdm);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c4_polymer_epdm;
    in.run_cmd = true;
    in.process_temp_c = 230.0;
    in.extruder_pressure_mpa = 42.0;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::c4_extruder_overpressure_or_temp,
          "C4 >35 MPa extruder pressure trips safe_hold");
  }
  // 3. C5 R290 > 150 g overcharge, E-stop latch persistence (C-7), and NaN LEL fail-safe purge (C-7)
  {
    FeedstockCellInterlock ctl(CellId::c5_mep_hub);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c5_mep_hub;
    in.run_cmd = true;
    in.process_temp_c = 80.0;
    in.r290_charge_g = 140.0;
    in.lel_gas_pct = 1.0;
    ctl.step(in, 0.1);
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::running && o.r290_fill_enable && !o.exhaust_purge_cmd, "C5 <150 g R290 runs cleanly");

    in.r290_charge_g = 155.0;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::c5_r290_overcharge_or_lel &&
              !o.r290_fill_enable && o.exhaust_purge_cmd,
          "C5 >150 g R290 kills fill and activates exhaust purge");

    // C-7: pressing E-stop after R290 trip MUST keep exhaust purge latched ON!
    in.r290_charge_g = 0.0;
    in.estop_clear = false;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::estop_active && o.exhaust_purge_cmd,
          "C-7: E-stop does NOT extinguish latched C5 flammable R290 exhaust purge");
  }
  {
    FeedstockCellInterlock ctl(CellId::c5_mep_hub);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c5_mep_hub;
    in.run_cmd = false;
    in.lel_gas_pct = std::numeric_limits<double>::quiet_NaN();
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::invalid_telemetry && o.exhaust_purge_cmd,
          "C-7: NaN LEL gas sensor on C5 fails safe with forced exhaust_purge_cmd=true");
  }
  {
    FeedstockCellInterlock ctl(CellId::c5_mep_hub);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c5_mep_hub;
    in.run_cmd = false;  // Even while idle!
    in.lel_gas_pct = 15.0;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::c5_r290_overcharge_or_lel && o.exhaust_purge_cmd,
          "C5 high LEL even while idle trips safe_hold and forces exhaust purge");
  }
  // 4. Solar buffer <20% SOC load-shedding + C-8 regression (no precheck skip entering OR exiting furnace_hold_shed)
  {
    FeedstockCellInterlock c1_ctl(CellId::c1_calciner);
    FeedstockCellInputs in1{};
    in1.cell_id = CellId::c1_calciner;
    in1.run_cmd = true;
    in1.solar_buffer_soc_pct = 15.0;
    in1.process_temp_c = 780.0;
    auto o1 = c1_ctl.step(in1, 0.1);
    check(o1.state == CellState::idle && o1.load_shed_noncritical && !o1.heater_or_furnace_enable,
          "low solar SOC sheds C1 non-critical calciner/mill");

    // C-8: Cold C2 in idle under low SOC must NOT skip precheck into furnace_hold_shed
    FeedstockCellInterlock c2_cold(CellId::c2_steel_pt);
    FeedstockCellInputs in2{};
    in2.cell_id = CellId::c2_steel_pt;
    in2.run_cmd = true;
    in2.solar_buffer_soc_pct = 15.0;
    in2.process_temp_c = 1580.0;
    in2.coolant_flow_lpm = 35.0;
    in2.scrap_moisture_pct = 0.02;
    in2.strand_proof_mpa = 0.0;
    auto oc = c2_cold.step(in2, 0.1);
    check(oc.state == CellState::idle && !oc.heater_or_furnace_enable && !oc.furnace_hold_protected,
          "C-8: cold C2 in idle does not skip precheck under low SOC");

    // Running C3 enters furnace_hold_shed on low SOC, then MUST pass through precheck on SOC recovery
    FeedstockCellInterlock c3_ctl(CellId::c3_al_glazing);
    FeedstockCellInputs in3{};
    in3.cell_id = CellId::c3_al_glazing;
    in3.run_cmd = true;
    in3.solar_buffer_soc_pct = 65.0;
    in3.process_temp_c = 1340.0;
    in3.coolant_flow_lpm = 35.0;
    in3.scrap_moisture_pct = 0.02;
    c3_ctl.step(in3, 0.1);  // precheck
    c3_ctl.step(in3, 0.1);  // running
    in3.solar_buffer_soc_pct = 15.0;
    auto o3 = c3_ctl.step(in3, 0.1);
    check(o3.state == CellState::furnace_hold_shed && o3.furnace_hold_protected && o3.heater_or_furnace_enable &&
              !o3.feed_charge_enable,
          "low solar SOC protects active C3 molten hold heater while halting new charge");
    in3.solar_buffer_soc_pct = 60.0;
    o3 = c3_ctl.step(in3, 0.1);
    check(o3.state == CellState::precheck && !o3.feed_charge_enable,
          "C-8: exiting furnace_hold_shed returns through precheck before running");
  }
  // 5. H-7 rising-edge reset check + C2 wet scrap + C4 temp/shedding
  {
    FeedstockCellInterlock ctl(CellId::c2_steel_pt);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c2_steel_pt;
    in.run_cmd = true;
    in.process_temp_c = 1580.0;
    in.coolant_flow_lpm = 5.0;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::furnace_coolant_loss, "C2 coolant loss trips");
    in.run_cmd = false;
    in.reset_cmd = true;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold, "C2 reset refused while coolant still low");
    in.coolant_flow_lpm = 35.0;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold, "H-7: held reset_cmd does NOT auto-reset once coolant recovers");
    in.reset_cmd = false;
    ctl.step(in, 0.1);
    in.reset_cmd = true;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::idle && o.fault == CellFault::none, "C2 resets on fresh rising edge after recovery");

    in.reset_cmd = false;
    in.run_cmd = true;
    in.scrap_moisture_pct = 0.25;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::molten_wet_scrap_hazard, "C2 wet scrap trips");
  }
  {
    FeedstockCellInterlock ctl(CellId::c4_polymer_epdm);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c4_polymer_epdm;
    in.run_cmd = true;
    in.process_temp_c = 230.0;
    in.extruder_pressure_mpa = 20.0;
    ctl.step(in, 0.1);
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::running && o.heater_or_furnace_enable && o.feed_charge_enable, "C4 runs nominally");
    in.process_temp_c = 305.0;
    o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::c4_extruder_overpressure_or_temp, "C4 >280 C trips");
  }
  {
    FeedstockCellInterlock ctl(CellId::c4_polymer_epdm);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c4_polymer_epdm;
    in.run_cmd = true;
    in.process_temp_c = 230.0;
    in.solar_buffer_soc_pct = 12.0;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::idle && o.load_shed_noncritical && !o.furnace_hold_protected,
          "low solar SOC sheds C4 polymer extruder cleanly");
  }
  // 6. E-stop, zero dt_s, NaN telemetry & M-6 config upper-bound validation
  {
    FeedstockCellInterlock ctl(CellId::c1_calciner);
    FeedstockCellInputs in{};
    in.cell_id = CellId::c1_calciner;
    in.estop_clear = false;
    auto o = ctl.step(in, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::estop_active, "E-stop trips safe_hold");

    FeedstockCellInterlock ctl_dt(CellId::c1_calciner);
    FeedstockCellInputs in_dt{};
    in_dt.cell_id = CellId::c1_calciner;
    o = ctl_dt.step(in_dt, 0.0);
    check(o.state == CellState::safe_hold && o.fault == CellFault::invalid_telemetry, "zero dt_s trips safe_hold");

    FeedstockCellInterlock ctl_nan(CellId::c1_calciner);
    FeedstockCellInputs in_nan{};
    in_nan.cell_id = CellId::c1_calciner;
    in_nan.process_temp_c = std::numeric_limits<double>::quiet_NaN();
    o = ctl_nan.step(in_nan, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::invalid_telemetry, "NaN telemetry trips safe_hold");

    FeedstockCellConfig bad{};
    bad.c2_min_proof_1450_mpa = 1500.0;  // M-6: exceeds c2_min_proof_1860_mpa (1395)
    FeedstockCellInterlock ctl_bad(CellId::c2_steel_pt, bad);
    check(ctl_bad.state() == CellState::safe_hold && ctl_bad.fault() == CellFault::invalid_telemetry,
          "M-6: inverted C2 proof thresholds fail closed in ctor");

    // R2-L3 regression: corrupted NaN config threshold on C5 fails safe with forced exhaust_purge_cmd=true
    FeedstockCellConfig bad_c5{};
    bad_c5.c5_max_lel_pct = std::numeric_limits<double>::quiet_NaN();
    FeedstockCellInterlock ctl_c5_nan(CellId::c5_mep_hub, bad_c5);
    FeedstockCellInputs in_c5{};
    in_c5.cell_id = CellId::c5_mep_hub;
    in_c5.lel_gas_pct = 50.0;
    o = ctl_c5_nan.step(in_c5, 0.1);
    check(o.state == CellState::safe_hold && o.fault == CellFault::invalid_telemetry && o.exhaust_purge_cmd,
          "R2-L3: NaN C5 config threshold fails safe with exhaust_purge_cmd=true");
  }
}

}  // namespace

int main() {
  test_c1_calciner_interlocks();
  test_c2_steel_oes_routing_and_proof();
  test_c3_molten_moisture_c4_pressure_c5_r290_and_solar_shedding();
  if (g_fails != 0) {
    std::cerr << "FAILED: acms_v2_feedstock_cell_interlock_tests (" << g_fails << "/" << g_checks << ")\n";
    return 1;
  }
  std::cout << "PASS: acms_v2_feedstock_cell_interlock_tests (" << g_checks << " checks)\n";
  return 0;
}

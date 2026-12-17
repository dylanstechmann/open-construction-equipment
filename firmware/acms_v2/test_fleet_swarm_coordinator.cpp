// SPDX-License-Identifier: Apache-2.0
// Strict C++17 host tests for non-safety-rated ACMS-V2 Fleet Bootstrap & Stage 5 Swarm Coordinator.

#include "fleet_swarm_coordinator.hpp"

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

void test_atomic_reservation_and_pod_soc_gates() {
  // 1. Nominal multi-site build reservation & clean completion
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 42;
    in.pod_gross_mass_t = 17.92;
    in.vehicle_soc_pct = 72.0;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_build_site && o.active_site_reservation_id == 42 &&
              o.pod_dispatch_enable && o.mset_exterior_dispatch_enable && o.mserve_indoor_dispatch_enable,
          "nominal build dispatch reserves site 42 and enables pod/M-SET/M-SERVE");

    // Attempting to reassign site ID mid-build without release trips machine_double_booking immediately!
    in.requested_site_id = 99;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::machine_double_booking &&
              o.active_site_reservation_id == 0 && !o.pod_dispatch_enable && !o.mset_exterior_dispatch_enable,
          "mid-build site reassignment trips machine_double_booking");
  }
  // 2. Zero-1-tick double-booking on entry when machine_already_reserved_elsewhere or site_id==0
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 7;
    in.machine_already_reserved_elsewhere = true;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::machine_double_booking &&
              !o.pod_dispatch_enable && o.active_site_reservation_id == 0,
          "0-tick reject when machine already reserved elsewhere");

    FleetSwarmCoordinator coord0;
    in.machine_already_reserved_elsewhere = false;
    in.requested_site_id = 0;
    o = coord0.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::machine_double_booking,
          "0-tick reject on zero requested_site_id");
  }
  // 3. Overweight >20.0 t pod & zero-weight pod both rejected at 0 ticks
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_replication_kit;
    in.requested_site_id = 10;
    in.pod_gross_mass_t = 21.5;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::pod_overweight_limit &&
              !o.pod_dispatch_enable && !o.replication_fab_enable,
          "overweight >20.0 t ISO pod blocked at 0 ticks");

    FleetSwarmCoordinator coord_z;
    in.pod_gross_mass_t = 0.0;
    o = coord_z.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::pod_overweight_limit,
          "zero pod mass blocked");
  }
  // 4. Low SoC <25% return-to-hub reserve blocks build, replication, and Stage 5 dispatch
  for (FleetMode m : {FleetMode::dispatch_build_site, FleetMode::dispatch_replication_kit,
                      FleetMode::stage5_p2_preventive, FleetMode::stage5_p1_urgent}) {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = m;
    in.requested_site_id = 5;
    in.vehicle_soc_pct = 21.0;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::low_soc_return_reserve &&
              !o.pod_dispatch_enable && !o.mserve_indoor_dispatch_enable,
          "low <25% SoC blocks dispatch across all build and maintenance modes");
  }
}

void test_storm_wind_selective_recall_and_thermal_blackout() {
  // 1. Wind >12.0 m/s disables exterior M-SET and issues storm recall while allowing indoor M-SERVE to continue
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 12;
    in.wind_gust_mps = 16.5;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_build_site && !o.mset_exterior_dispatch_enable &&
              o.mset_storm_recall_cmd && o.mserve_indoor_dispatch_enable,
          "wind >12 m/s inhibits exterior M-SET with storm recall while indoor M-SERVE continues");

    // Attempting forced exterior M-SET override above 12 m/s immediately trips safe_hold!
    in.force_mset_exterior_cmd = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::storm_wind_crane_inhibit &&
              !o.mset_exterior_dispatch_enable && o.mset_storm_recall_cmd,
          "forced exterior M-SET override in >12 m/s wind trips safe_hold");
  }
  // 2. Crucible thermal buffer <2.0 MWh immediately halts build/replication draw to prevent freeze
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_replication_kit;
    in.requested_site_id = 3;
    in.thermal_buffer_mwh = 16.0;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_replication_kit && o.replication_fab_enable,
          "replication kit fab active with healthy thermal buffer");
    in.thermal_buffer_mwh = 1.5;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::crucible_thermal_low &&
              !o.replication_fab_enable && !o.pod_dispatch_enable,
          "thermal buffer <2.0 MWh trips crucible_thermal_low");
  }
}

void test_stage5_p1_preemption_and_t10_rescue() {
  // 1. P1 urgent alert preempts active P2 preventive route seamlessly (0-tick preemption!)
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::stage5_p2_preventive;
    in.wind_gust_mps = 15.0;  // Storm outside, indoor SPINE-2700 maintenance continues!
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::stage5_p2_preventive && o.p2_preventive_enable &&
              o.mserve_indoor_dispatch_enable && o.mset_storm_recall_cmd,
          "indoor Stage 5 P2 preventive operates safely during outdoor storm");

    in.p1_urgent_alert = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::stage5_p1_urgent && o.p1_urgent_dispatch_enable &&
              !o.p2_preventive_enable && o.p2_preempted_for_p1 && o.mserve_indoor_dispatch_enable,
          "P1 urgent alert immediately preempts active P2 preventive route");

    // Completing P1 mission clears back to idle cleanly
    in.p1_urgent_alert = false;
    in.mission_complete = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::idle && !o.p1_urgent_dispatch_enable, "P1 completion returns to idle");
  }
  // 2. P1 urgent alert already active on idle P2 request directly dispatches P1!
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::stage5_p2_preventive;
    in.p1_urgent_alert = true;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::stage5_p1_urgent && o.p1_urgent_dispatch_enable && o.p2_preempted_for_p1,
          "active P1 alert preempts new P2 request from idle");
  }
  // 3. Stranded robot triggers automatic T10 rescue van dispatch; fails closed if 0 rescue vans available
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::stage5_p2_preventive;
    coord.step(in, 1.0);
    in.stranded_robot_alert = true;
    in.available_rescue_vans = 2;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable &&
              !o.p2_preventive_enable,
          "stranded robot alert escalates immediately to T10 rescue recovery");
    in.stranded_robot_alert = false;
    in.mission_complete = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::idle && !o.t10_rescue_van_dispatch_enable, "T10 rescue completes to idle");

    FleetSwarmCoordinator coord_no_van;
    FleetInputs in2{};
    in2.stranded_robot_alert = true;
    in2.available_rescue_vans = 0;
    o = coord_no_van.step(in2, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::rescue_fleet_unavailable &&
              !o.t10_rescue_van_dispatch_enable,
          "0 available rescue vans fails closed on stranded robot alert");
  }
}

void test_reset_edge_estop_abort_timeout_and_bad_inputs() {
  // 1. E-stop & held reset_cmd cannot auto-reset; unstowed crane blocks reset
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 4;
    coord.step(in, 1.0);
    in.estop_clear = false;
    in.reset_cmd = true;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::estop_active, "E-stop trips safe_hold");

    in.estop_clear = true;
    in.mode_cmd = FleetMode::none;
    o = coord.step(in, 1.0);  // reset_cmd still held high (no rising edge!)
    check(o.state == FleetState::safe_hold, "held reset_cmd does not auto-reset on E-stop release");

    in.reset_cmd = false;
    coord.step(in, 1.0);
    in.mset_crane_stowed = false;  // Unstowed crane blocks reset
    in.reset_cmd = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold, "unstowed crane blocks safe_hold reset");

    in.reset_cmd = false;
    coord.step(in, 1.0);
    in.mset_crane_stowed = true;
    in.reset_cmd = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::idle && o.fault == FleetFault::none,
          "rising-edge reset with crane stowed returns cleanly to idle");
  }
  // 2. Illegal hot switch, clean abort, timeout, NaN, zero dt_s, invalid enum & invalid config
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 8;
    coord.step(in, 1.0);
    in.mode_cmd = FleetMode::dispatch_replication_kit;  // Hot switch!
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "illegal hot mode switch faults closed");

    FleetSwarmCoordinator coord_ab;
    FleetInputs in_ab{};
    in_ab.mode_cmd = FleetMode::dispatch_build_site;
    in_ab.requested_site_id = 9;
    coord_ab.step(in_ab, 1.0);
    in_ab.mode_cmd = FleetMode::none;
    o = coord_ab.step(in_ab, 1.0);
    check(o.state == FleetState::idle && o.active_site_reservation_id == 0,
          "clean mode_cmd=none releases site reservation back to idle");

    FleetSwarmCoordinator coord_to;
    FleetInputs in_to{};
    in_to.mode_cmd = FleetMode::stage5_p2_preventive;
    coord_to.step(in_to, 1.0);
    o = coord_to.step(in_to, 4000.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::stage_timeout,
          "mission timeout trips stage_timeout");

    FleetSwarmCoordinator coord_nan;
    FleetInputs in_nan{};
    in_nan.wind_gust_mps = std::numeric_limits<double>::quiet_NaN();
    o = coord_nan.step(in_nan, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "NaN wind telemetry fails closed");

    FleetSwarmCoordinator coord_dt;
    FleetInputs in_dt{};
    o = coord_dt.step(in_dt, 0.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "zero dt_s fails closed");

    FleetSwarmCoordinator coord_en;
    FleetInputs in_en{};
    in_en.mode_cmd = static_cast<FleetMode>(77);
    o = coord_en.step(in_en, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "invalid FleetMode enum fails closed");

    FleetConfig bad{};
    bad.max_pod_gross_t = 50.0;  // Exceeds 25 t safety config cap
    FleetSwarmCoordinator coord_bad(bad);
    check(coord_bad.state() == FleetState::safe_hold && coord_bad.fault() == FleetFault::invalid_telemetry,
          "invalid FleetConfig fails closed in ctor");
  }
}

void test_nominal_completions_and_adversarial_edge_cases() {
  // 1. Clean build-site and replication-kit completions release reservation
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 101;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_build_site && coord.active_site_reservation_id() == 101,
          "build site 101 reserved");
    in.mission_complete = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::idle && o.active_site_reservation_id == 0 && !o.pod_dispatch_enable,
          "build site 101 releases cleanly on completion");

    in.mode_cmd = FleetMode::dispatch_replication_kit;
    in.requested_site_id = 202;
    in.mission_complete = false;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_replication_kit && o.replication_fab_enable &&
              o.active_site_reservation_id == 202,
          "replication kit 202 active");
    in.mission_complete = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::idle && !o.replication_fab_enable && o.active_site_reservation_id == 0,
          "replication kit 202 releases cleanly on completion");
  }
  // 2. Direct P1 urgent dispatch & refusal to drop P1 on mode_cmd=none while alert still active
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::stage5_p1_urgent;
    in.p1_urgent_alert = true;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::stage5_p1_urgent && o.p1_urgent_dispatch_enable && !o.p2_preempted_for_p1,
          "direct P1 urgent dispatch works cleanly");
    // T10 rescue escalates even over active P1 if robot strands!
    in.stranded_robot_alert = true;
    in.available_rescue_vans = 2;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable &&
              !o.p1_urgent_dispatch_enable,
          "stranded robot escalates from P1 to T10 rescue");
    // T10 rescue refuses to return to idle while stranded_robot_alert remains active
    in.mission_complete = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable,
          "T10 rescue holds active while stranded_robot_alert remains true");
  }
  // 3. Direct T10 rescue blocked on low SoC (<25%) and negative / Inf telemetry fail closed
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::t10_rescue_recovery;
    in.vehicle_soc_pct = 18.0;
    in.available_rescue_vans = 2;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::low_soc_return_reserve &&
              !o.t10_rescue_van_dispatch_enable,
          "T10 rescue blocks dispatch below 25% SoC");

    FleetSwarmCoordinator coord_neg;
    FleetInputs in_neg{};
    in_neg.pod_gross_mass_t = -2.0;
    o = coord_neg.step(in_neg, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "negative pod mass fails closed");

    FleetSwarmCoordinator coord_inf;
    FleetInputs in_inf{};
    in_inf.thermal_buffer_mwh = std::numeric_limits<double>::infinity();
    o = coord_inf.step(in_inf, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "infinite thermal buffer fails closed");

    FleetSwarmCoordinator coord_soc;
    FleetInputs in_soc{};
    in_soc.vehicle_soc_pct = 105.0;
    o = coord_soc.step(in_soc, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry,
          "SoC >100% fails closed");

    // Reset blocked while pod overweight or crucible low
    FleetSwarmCoordinator coord_rb;
    FleetInputs in_rb{};
    in_rb.thermal_buffer_mwh = 0.5;
    coord_rb.step(in_rb, 1.0);
    in_rb.thermal_buffer_mwh = 16.0;
    in_rb.pod_gross_mass_t = 22.0;  // Still overweight!
    in_rb.reset_cmd = true;
    o = coord_rb.step(in_rb, 1.0);
    check(o.state == FleetState::safe_hold, "reset blocked while pod remains >20 t");
    in_rb.reset_cmd = false;
    coord_rb.step(in_rb, 1.0);
    in_rb.pod_gross_mass_t = 17.5;
    in_rb.reset_cmd = true;
    o = coord_rb.step(in_rb, 1.0);
    check(o.state == FleetState::idle && o.fault == FleetFault::none,
          "reset succeeds once pod <=20 t and buffer >=2 MWh");
  }
  // 4. Direct P2 preventive completion & wind boundary at exact 12.0 m/s
  {
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::dispatch_build_site;
    in.requested_site_id = 77;
    in.wind_gust_mps = 12.0;  // Exact boundary allowed!
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_build_site && o.mset_exterior_dispatch_enable && !o.mset_storm_recall_cmd,
          "exact 12.0 m/s wind boundary authorizes M-SET");
    in.wind_gust_mps = 12.1;  // Just over boundary -> immediate recall!
    o = coord.step(in, 1.0);
    check(o.state == FleetState::dispatch_build_site && !o.mset_exterior_dispatch_enable && o.mset_storm_recall_cmd,
          "12.1 m/s wind immediately recalls exterior M-SET");

    FleetSwarmCoordinator coord_p2;
    FleetInputs in_p2{};
    in_p2.mode_cmd = FleetMode::stage5_p2_preventive;
    o = coord_p2.step(in_p2, 1.0);
    check(o.state == FleetState::stage5_p2_preventive && o.p2_preventive_enable, "P2 preventive starts");
    in_p2.mission_complete = true;
    o = coord_p2.step(in_p2, 1.0);
    check(o.state == FleetState::idle && !o.p2_preventive_enable, "P2 preventive completes cleanly");
  }
  // 5. Round 1 #1A/#1B/#1C/#1D & #8 regressions: P1 hold on mode_cmd=none, P1->T10 clean completion,
  //    0-tick hot-switch reject during escalations, stale mission_complete guard, and predicted_p1_sla_h > 4.0 h
  {
    // 1A + 1D: active stage5_p1_urgent holds active on mode_cmd=none AND ignores stale mission_complete while alert active
    FleetSwarmCoordinator coord;
    FleetInputs in{};
    in.mode_cmd = FleetMode::stage5_p1_urgent;
    in.p1_urgent_alert = true;
    auto o = coord.step(in, 1.0);
    check(o.state == FleetState::stage5_p1_urgent && o.p1_urgent_dispatch_enable, "P1 active");
    in.mode_cmd = FleetMode::none;
    in.mission_complete = true;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::stage5_p1_urgent && o.p1_urgent_dispatch_enable && o.fault == FleetFault::none,
          "1A/1D: mode_cmd=none + stale mission_complete keeps active P1 urgent alert running");
    in.p1_urgent_alert = false;
    o = coord.step(in, 1.0);
    check(o.state == FleetState::idle && !o.p1_urgent_dispatch_enable,
          "1A/1D: P1 clears cleanly to idle once alert clears");

    // 1B: P1 -> T10 escalation completes cleanly to idle while caller still holds mode_cmd=stage5_p1_urgent
    FleetSwarmCoordinator coord_t10;
    FleetInputs in_t10{};
    in_t10.mode_cmd = FleetMode::stage5_p1_urgent;
    in_t10.p1_urgent_alert = true;
    coord_t10.step(in_t10, 1.0);
    in_t10.stranded_robot_alert = true;
    o = coord_t10.step(in_t10, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable, "P1->T10 escalated");
    in_t10.stranded_robot_alert = false;
    in_t10.mission_complete = true;
    o = coord_t10.step(in_t10, 1.0);
    check(o.state == FleetState::idle && o.fault == FleetFault::none,
          "1B: P1->T10 completes cleanly to idle even with origin mode_cmd=stage5_p1_urgent");

    // 1C (0-tick): hot-switching to dispatch_build_site during active T10 rescue faults immediately!
    FleetSwarmCoordinator coord_hs1;
    FleetInputs in_hs1{};
    in_hs1.mode_cmd = FleetMode::t10_rescue_recovery;
    in_hs1.stranded_robot_alert = true;
    coord_hs1.step(in_hs1, 1.0);
    in_hs1.mode_cmd = FleetMode::dispatch_build_site;
    o = coord_hs1.step(in_hs1, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry &&
              !o.t10_rescue_van_dispatch_enable,
          "1C: illegal hot-switch during active T10 rescue trips invalid_telemetry at 0 ticks");

    // 1C (1-tick bypass closed): simultaneous p1_urgent_alert + illegal hot-switch from P2 -> build faults at 0 ticks!
    FleetSwarmCoordinator coord_hs2;
    FleetInputs in_hs2{};
    in_hs2.mode_cmd = FleetMode::stage5_p2_preventive;
    coord_hs2.step(in_hs2, 1.0);
    in_hs2.p1_urgent_alert = true;
    in_hs2.mode_cmd = FleetMode::dispatch_build_site;
    o = coord_hs2.step(in_hs2, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::invalid_telemetry &&
              !o.p1_urgent_dispatch_enable,
          "1C: simultaneous P1 alert + illegal hot-switch fails closed at 0 ticks (no 1-tick bypass)");

    // #8: predicted_p1_sla_h > 4.0 h fails closed on P1 dispatch & P2->P1 preemption
    FleetSwarmCoordinator coord_sla;
    FleetInputs in_sla{};
    in_sla.mode_cmd = FleetMode::stage5_p1_urgent;
    in_sla.predicted_p1_sla_h = 5.5;
    o = coord_sla.step(in_sla, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::rescue_fleet_unavailable &&
              !o.p1_urgent_dispatch_enable,
          "predicted P1 SLA >4.0 h fails closed on direct P1 dispatch");

    FleetSwarmCoordinator coord_sla2;
    FleetInputs in_sla2{};
    in_sla2.mode_cmd = FleetMode::stage5_p2_preventive;
    coord_sla2.step(in_sla2, 1.0);
    in_sla2.p1_urgent_alert = true;
    in_sla2.predicted_p1_sla_h = 6.0;
    o = coord_sla2.step(in_sla2, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::rescue_fleet_unavailable &&
              !o.p1_urgent_dispatch_enable,
          "predicted P1 SLA >4.0 h fails closed on P2->P1 preemption");
  }
  // 6. Round 2 #1 & #2 regressions: chained P2->P1(explicit)->T10, idle+mode_cmd->T10, and reset blocked while
  //    stranded_robot_alert + 0 rescue vans or P1 SLA breach persists!
  {
    // Trigger A: P2 -> P1 (caller acknowledges P1) -> T10 stays active on subsequent ticks & completes cleanly
    FleetSwarmCoordinator coord_ch;
    FleetInputs in{};
    in.mode_cmd = FleetMode::stage5_p2_preventive;
    coord_ch.step(in, 1.0);
    in.p1_urgent_alert = true;
    in.mode_cmd = FleetMode::stage5_p1_urgent;
    auto o = coord_ch.step(in, 1.0);
    check(o.state == FleetState::stage5_p1_urgent && o.p1_urgent_dispatch_enable, "P2->P1 explicit");
    in.stranded_robot_alert = true;
    o = coord_ch.step(in, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable, "P1->T10 escalated");
    o = coord_ch.step(in, 1.0);  // Tick 4: caller still holds stage5_p1_urgent!
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable && o.fault == FleetFault::none,
          "R2-1A: chained P2->P1(explicit)->T10 stays active on tick 4");
    in.stranded_robot_alert = false;
    in.mission_complete = true;
    o = coord_ch.step(in, 1.0);
    check(o.state == FleetState::idle && o.fault == FleetFault::none, "R2-1A: chained T10 completes cleanly");

    // Trigger B: idle + caller asserting stage5_p2_preventive simultaneously with stranded_robot_alert
    FleetSwarmCoordinator coord_id;
    FleetInputs in_id{};
    in_id.mode_cmd = FleetMode::stage5_p2_preventive;
    in_id.stranded_robot_alert = true;
    o = coord_id.step(in_id, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable, "R2-1B: idle->T10 tick 1");
    o = coord_id.step(in_id, 1.0);
    check(o.state == FleetState::t10_rescue_recovery && o.t10_rescue_van_dispatch_enable && o.fault == FleetFault::none,
          "R2-1B: idle->T10 stays active on tick 2 with unchanged mode_cmd");

    // R2-2: reset blocked while stranded_robot_alert && available_rescue_vans==0 OR p1_urgent_alert && SLA > 4 h
    FleetSwarmCoordinator coord_r1;
    FleetInputs in_r1{};
    in_r1.stranded_robot_alert = true;
    in_r1.available_rescue_vans = 0;
    coord_r1.step(in_r1, 1.0);
    in_r1.mode_cmd = FleetMode::none;
    in_r1.reset_cmd = true;
    o = coord_r1.step(in_r1, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::rescue_fleet_unavailable,
          "R2-2: reset blocked while stranded_robot_alert with 0 vans persists");

    FleetSwarmCoordinator coord_r2;
    FleetInputs in_r2{};
    in_r2.mode_cmd = FleetMode::stage5_p1_urgent;
    in_r2.p1_urgent_alert = true;
    in_r2.predicted_p1_sla_h = 6.0;
    coord_r2.step(in_r2, 1.0);
    in_r2.mode_cmd = FleetMode::none;
    in_r2.reset_cmd = true;
    o = coord_r2.step(in_r2, 1.0);
    check(o.state == FleetState::safe_hold && o.fault == FleetFault::rescue_fleet_unavailable,
          "R2-2: reset blocked while active P1 alert exceeds 4.0 h SLA");
  }
}

}  // namespace

int main() {
  test_atomic_reservation_and_pod_soc_gates();
  test_storm_wind_selective_recall_and_thermal_blackout();
  test_stage5_p1_preemption_and_t10_rescue();
  test_reset_edge_estop_abort_timeout_and_bad_inputs();
  test_nominal_completions_and_adversarial_edge_cases();
  if (g_fails != 0) {
    std::cerr << "FAILED: acms_v2_fleet_swarm_coordinator_tests (" << g_fails << "/" << g_checks << ")\n";
    return 1;
  }
  std::cout << "PASS: acms_v2_fleet_swarm_coordinator_tests (" << g_checks << " checks)\n";
  return 0;
}

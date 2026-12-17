# SPDX-License-Identifier: Apache-2.0
"""Comprehensive SI self-replication, 365d storm dispatch, Stage 5 SLA, anti-spoofing & CLI tests for ACMS-V2 Fleet Bootstrap."""

from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_fleet_bootstrap import (
    ACMS_V2_FLEET_SCHEMA,
    FLEET_RECORD_FIELDS,
    FLEET_SYNTHETIC_PROVENANCE,
    FLEET_USER_PROVENANCE,
    PV_REPLICATION_MODES,
    acms_v2_fleet_json,
    analyze_fleet_records,
    fleet_records_to_csv,
    parse_fleet_csv,
    run_acms_v2_fleet_suite,
    simulate_365day_multisite_and_storm_dispatch,
    simulate_causal_self_replication,
    solve_fleet_bootstrap_and_swarm,
    solve_machine_mass_energy_closure,
    solve_stage5_maintenance_swarm,
    synthetic_fleet_records,
)
from open_construction_equipment.acms_v2_fleet_drawings import FLEET_DRAWING_FILES, render_fleet_drawings
from open_construction_equipment.config import ConfigError
from open_construction_equipment.validation import _validate_against_local_schema, repository_root

ROOT = repository_root()


class AcmsV2FleetBootstrapTests(unittest.TestCase):
    def test_mass_energy_closure_mode_a_and_mode_b(self) -> None:
        ma = solve_machine_mass_energy_closure("mode_a_commodity_pv_panels")
        mb = solve_machine_mass_energy_closure("mode_b_c3_laminated_pv")
        # Site crew: 40.82 t = 34.86 t hub-made (85.4%) + 5.96 t compact OEM (168.0 MWh)
        self.assertAlmostEqual(ma["siteFleet"]["totalMass_t"], 40.82, places=2)
        self.assertAlmostEqual(ma["siteFleet"]["hubMadeMass_t"], 34.86, places=2)
        self.assertAlmostEqual(ma["siteFleet"]["oemCoreMass_t"], 5.96, places=2)
        self.assertAlmostEqual(ma["siteFleet"]["hubMadeFraction"], 0.854, places=3)
        self.assertAlmostEqual(ma["siteFleet"]["hubFabEnergy_MWh"], 168.0, places=1)
        # Mode A hub: 45.5% hub-made (222 t OEM PV panels), 978 MWh kit
        self.assertAlmostEqual(ma["daughterHub"]["hubMadeNonBallastFraction"], 0.455, places=3)
        self.assertAlmostEqual(ma["combinedReplicationKit"]["totalFabEnergy_MWh"], 978.0, places=1)
        # Mode B hub: 90.5% hub-made (12 t raw Si cells laminated in C3), 1,508 MWh kit
        self.assertAlmostEqual(mb["daughterHub"]["hubMadeNonBallastFraction"], 0.9047, places=3)
        self.assertAlmostEqual(mb["combinedReplicationKit"]["totalFabEnergy_MWh"], 1508.0, places=1)

    def test_causal_1095_day_discrete_replication_and_latency(self) -> None:
        r_a = simulate_causal_self_replication(pv_mode="mode_a_commodity_pv_panels", replication_allocation_fraction=0.25)
        r_b = simulate_causal_self_replication(pv_mode="mode_b_c3_laminated_pv", replication_allocation_fraction=0.25)
        self.assertEqual(r_a["commissioningLatencyDays"], 45)
        self.assertEqual(r_a["year1ActiveHubs"], 3)
        self.assertEqual(r_a["endActiveHubs"], 139)
        self.assertGreater(r_a["endCumulativeV2Mansions"], 3900)
        self.assertEqual(r_b["year1ActiveHubs"], 2)
        self.assertEqual(r_b["endActiveHubs"], 31)
        self.assertGreater(r_b["endCumulativeV2Mansions"], 1200)
        # Higher commissioning latency must causally slow doubling (monotonicity check!)
        r_slow = simulate_causal_self_replication(
            pv_mode="mode_a_commodity_pv_panels",
            replication_allocation_fraction=0.25,
            commissioning_latency_days=90,
        )
        self.assertLess(r_slow["endActiveHubs"], r_a["endActiveHubs"])
        # Zero allocation stays at 1 hub and builds ~70 V2/yr * 3 yr
        r_zero = simulate_causal_self_replication(replication_allocation_fraction=0.0)
        self.assertEqual(r_zero["endActiveHubs"], 1)
        self.assertGreaterEqual(r_zero["endCumulativeV2Mansions"], 210)
        # Exceeding 75% allocation raises ConfigError
        with self.assertRaises(ConfigError):
            simulate_causal_self_replication(replication_allocation_fraction=0.80)

    def test_365day_storm_dispatch_and_stage5_scale_sweep(self) -> None:
        d365 = simulate_365day_multisite_and_storm_dispatch()
        self.assertTrue(d365["meetsStormAndDispatchGates"])
        self.assertEqual(d365["daysSimulated"], 365)
        self.assertEqual(d365["stormBlackoutDays"], 8)
        self.assertEqual(d365["crucibleFreezeEvents"], 0)
        self.assertEqual(d365["machineDoubleBookEvents"], 0)
        self.assertGreaterEqual(d365["completedV2MansionsPerYear"], 68)
        self.assertLessEqual(d365["maxPodGrossMass_t"], 20.0)
        # Round 1 #4 regression: exact energy conservation + genuine storm buffer drawdown above 2.0 MWh floor
        self.assertLess(d365["energyConservationResidual_MWh"], 1.0e-3)
        self.assertGreaterEqual(d365["minThermalAndLfpBuffer_MWh"], 2.0)
        self.assertLess(d365["minThermalAndLfpBuffer_MWh"], d365["bufferStart_MWh"])
        self.assertGreater(d365["annualStormStandbyEnergy_MWh"], 0.0)

        # Stage 5 sweep across 100..5,000 occupied mansions
        for n in (100, 500, 1000, 2500, 5000):
            s5 = solve_stage5_maintenance_swarm(occupied_mansions=n)
            self.assertTrue(s5["meetsStage5SlaAndCircularityGates"], f"failed at n={n}")
            self.assertLessEqual(s5["p1Sla99ResponseHours"], 4.0)
            self.assertLessEqual(s5["p1Sla99StormSurge2xHours"], 4.0)
            self.assertGreaterEqual(s5["c5CartridgeMassReuseFraction"], 0.85)
            self.assertAlmostEqual(s5["annualEnergyPerMansion_kWh"], 42.7, places=1)
            self.assertEqual(s5["humanTradeHoursPerMansionYear"], 0.0)
            self.assertEqual(s5["wallDemolitionEventsPerMansionYear"], 0)
        ref = solve_stage5_maintenance_swarm(occupied_mansions=1000)
        self.assertEqual(ref["rovingElectricMServeVans"], 3)
        self.assertAlmostEqual(ref["annualSolarElectricityFloor_USD"], 0.64, places=2)

    def test_suite_strict_schema_anti_spoofing_drawings_and_cli(self) -> None:
        schema = json.loads((ROOT / "schemas/acms-v2-fleet-result.schema.json").read_text(encoding="utf-8"))
        for mode in PV_REPLICATION_MODES:
            suite = run_acms_v2_fleet_suite(pv_mode=mode)
            self.assertEqual(suite["schema"], ACMS_V2_FLEET_SCHEMA)
            self.assertIs(suite["physicalValidationPerformed"], False)
            self.assertEqual(suite["testMatrix"]["totalAuditedRecords"], 24)
            self.assertEqual(suite["recordAnalysis"]["dataProvenance"], FLEET_SYNTHETIC_PROVENANCE)
            self.assertTrue(suite["fleetBootstrapPhysics"]["allAnalyticalGatesPass"])
            self.assertTrue(suite["recordAnalysis"]["fleetAuditSummary"]["allProfilesAndFaultsVerified"])
            self.assertIsNone(_validate_against_local_schema(suite, schema, schema.get("$defs", {}), "$"))

        # Anti-spoofing tests
        base = synthetic_fleet_records()
        # 1. Fault row with zero stimulus must fail
        no_stim = copy.deepcopy(base)
        for r in no_stim:
            if r["run_id"] == "FB-FLT-01":
                r["double_book_count"] = 0
                r["max_pod_gross_t"] = 17.5
        res_ns = analyze_fleet_records(no_stim, provenance=FLEET_USER_PROVENANCE)
        self.assertFalse(res_ns["dispatchSafetyFaultFailClosedCheck"]["failsClosedAsRequired"])
        self.assertFalse(res_ns["fleetAuditSummary"]["allProfilesAndFaultsVerified"])

        # 2. Exterior M-SET enabled during >12 m/s storm fails stormBlackoutThermalResilience
        bad_wind = copy.deepcopy(base)
        for r in bad_wind:
            if r["run_id"] == "FB-MS-02":
                r["mset_ext_enabled"] = True
        res_bw = analyze_fleet_records(bad_wind, provenance=FLEET_USER_PROVENANCE)
        self.assertFalse(res_bw["fleetAuditSummary"]["allRunsPassAllGates"])

        # 3. Overweight >20 t pod fails podWeightAndSocEnvelope
        bad_pod = copy.deepcopy(base)
        for r in bad_pod:
            if r["run_id"] == "FB-MS-01":
                r["max_pod_gross_t"] = 21.0
        res_bp = analyze_fleet_records(bad_pod, provenance=FLEET_USER_PROVENANCE)
        self.assertFalse(res_bp["fleetAuditSummary"]["allRunsPassAllGates"])

        # 4. Degraded C5 reuse <85% fails Stage 5 gate
        bad_c5 = copy.deepcopy(base)
        for r in bad_c5:
            if r["run_id"] == "FB-S5-05":
                r["c5_refurb_reuse_frac"] = 0.72
        res_c5 = analyze_fleet_records(bad_c5, provenance=FLEET_USER_PROVENANCE)
        self.assertFalse(res_c5["fleetAuditSummary"]["allRunsPassAllGates"])

        # 5. Round 1 #3A/#3B/#3C regressions: spoofing 100 mansions on M5_5000, calm wind on P2_storm,
        #    or crucible freeze / overweight pod / indoor M-SERVE off in stage5_maintenance all fail!
        spoof_m5 = copy.deepcopy(base)
        for r in spoof_m5:
            if r["profile_code"] == "M5_stage5_5000_mansions":
                r["occupied_mansions"] = 100
                r["roving_vans"] = 2
        self.assertFalse(analyze_fleet_records(spoof_m5, provenance=FLEET_USER_PROVENANCE)["fleetAuditSummary"]["allProfilesAndFaultsVerified"])

        calm_storm = copy.deepcopy(base)
        for r in calm_storm:
            if r["run_id"] == "FB-MS-02":
                r["wind_gust_mps"] = 0.0
                r["mset_ext_enabled"] = True
        self.assertFalse(analyze_fleet_records(calm_storm, provenance=FLEET_USER_PROVENANCE)["fleetAuditSummary"]["allRunsPassAllGates"])

        bad_s5_frz = copy.deepcopy(base)
        for r in bad_s5_frz:
            if r["run_id"] == "FB-S5-01":
                r["crucible_freeze_count"] = 2
                r["max_pod_gross_t"] = 25.0
                r["mserve_indoor_enabled"] = False
        self.assertFalse(analyze_fleet_records(bad_s5_frz, provenance=FLEET_USER_PROVENANCE)["fleetAuditSummary"]["allRunsPassAllGates"])

        # 6. Non-ASCII CSV or FB-FLT-* in wrong phase raises ConfigError
        with self.assertRaises(ConfigError):
            parse_fleet_csv(",".join(FLEET_RECORD_FIELDS) + "\nmultisite_campaign,FB-MS-01,P1_nominal_multisite,1,1,0,0,0,0,17.9,45,6,true,true,0,0.88,0,false,true\u00e9\n")
        bad_phase = copy.deepcopy(base)
        bad_phase[0]["run_id"] = "FB-FLT-99"
        with self.assertRaises(ConfigError):
            analyze_fleet_records(bad_phase, provenance=FLEET_USER_PROVENANCE)

        # Drawings & CLI round-trip
        svgs = render_fleet_drawings()
        self.assertEqual(tuple(svgs.keys()), FLEET_DRAWING_FILES)
        for name, svg in svgs.items():
            self.assertTrue(svg.isascii(), name)
            ET.fromstring(svg)

        with tempfile.TemporaryDirectory(prefix="oce-fleet-cli-") as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "fleet.csv"
            csv_path.write_text(fleet_records_to_csv(base), encoding="ascii")
            dwg_dir = tmp_path / "dwg"
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main([
                    "acms-v2", "--fleet", "--fleet-data", str(csv_path),
                    "--drawings-out", str(dwg_dir), "--output-dir", str(tmp_path / "out"), "--json",
                ])
            self.assertEqual(rc, 0, err.getvalue())
            doc = json.loads(out.getvalue())
            self.assertEqual(doc["recordAnalysis"]["dataProvenance"], FLEET_USER_PROVENANCE)
            self.assertEqual(len(list(dwg_dir.glob("*.svg"))), 3)
            self.assertEqual(acms_v2_fleet_json(doc), out.getvalue())

            # --fleet-data without --fleet fails closed with exit 2
            out2, err2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2):
                rc2 = cli.main(["acms-v2", "--fleet-data", str(csv_path)])
            self.assertEqual(rc2, 2)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Comprehensive SI physics, anti-spoofing, schema, drawings, and CLI tests for ACMS-V2 Rig 0 (M-EARTH Site Proof)."""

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
from open_construction_equipment.acms_v2_rig0 import (
    ACMS_V2_RIG0_SCHEMA,
    RIG0_RECORD_FIELDS,
    RIG0_SITE_CODES,
    RIG0_SYNTHETIC_PROVENANCE,
    RIG0_USER_PROVENANCE,
    acms_v2_rig0_json,
    analyze_rig0_records,
    evaluate_soil_feedstock_qualification,
    parse_rig0_csv,
    rig0_records_to_csv,
    run_acms_v2_rig0_suite,
    solve_rig0_mearth_site_mechanics,
    synthetic_rig0_records,
)
from open_construction_equipment.acms_v2_rig0_drawings import RIG0_DRAWING_FILES, render_rig0_drawings
from open_construction_equipment.config import ConfigError
from open_construction_equipment.validation import _validate_against_local_schema, repository_root

ROOT = repository_root()


class AcmsV2Rig0Tests(unittest.TestCase):
    def test_six_archetype_mechanics_rollover_piles_dewatering_and_assay(self) -> None:
        mech = solve_rig0_mearth_site_mechanics()
        self.assertTrue(mech["allSixArchetypesHandledAutonomously"])
        self.assertEqual(len(mech["siteArchetypes"]), 6)

        mob = mech["mobilityAndRollover"]
        self.assertTrue(mob["meetsMobilityAndRolloverGates"])
        self.assertAlmostEqual(mob["combinedCgHeight_m"], 0.9559, places=3)
        self.assertAlmostEqual(mob["halfTrackCenter_m"], 0.730, places=3)
        self.assertGreater(mob["staticRolloverSF"], 5.0)
        self.assertGreater(mob["dynamicRolloverSF"], 1.80)
        self.assertLessEqual(mob["autoSingleFaultStop15Pct_m"], 1.20)
        self.assertLessEqual(mob["manualSingleFaultStop15Pct_m"], 1.20)

        # At 12 deg IMU cutoff dynamic SF stays >= 1.50; at 15 deg it truthfully drops < 1.50 and fails!
        at12 = solve_rig0_mearth_site_mechanics(cross_slope_deg=12.0)["mobilityAndRollover"]
        self.assertGreaterEqual(at12["dynamicRolloverSF"], 1.50)
        self.assertTrue(at12["meetsMobilityAndRolloverGates"])
        at15 = solve_rig0_mearth_site_mechanics(cross_slope_deg=15.0)["mobilityAndRollover"]
        self.assertLess(at15["dynamicRolloverSF"], 1.50)
        self.assertFalse(at15["meetsMobilityAndRolloverGates"])

        fnd = mech["helicalPileAndPlateBearing"]
        self.assertTrue(fnd["meetsFoundationAndBearingGates"])
        self.assertAlmostEqual(fnd["ultimateCapacityPerPile_kN"], 368.0, places=1)
        self.assertEqual(fnd["v2MansionPileCount"], 39)
        self.assertGreaterEqual(fnd["v2MansionPileSF"], 2.0)
        self.assertEqual(fnd["v3Bunker18MNAnchorCount"], 144)
        self.assertAlmostEqual(fnd["plateProofStress_kPa"], 353.68, places=1)

        dew = mech["dewateringAndRockBreaker"]
        self.assertTrue(dew["meetsDewaterAndBreakerGates"])
        self.assertAlmostEqual(dew["dupuitDrawdownFlow_L_per_s"], 2.318, places=2)
        self.assertLess(dew["dewateringPumpPower_kW"], 1.0)
        self.assertAlmostEqual(dew["breakerHydraulicInput_kW"], 15.75, places=2)

        # Inline NIR/XRF qualification rejects peat (TOC 8.5%) and high sulfate (0.80%)
        peat = evaluate_soil_feedstock_qualification(toc_pct=8.5, sulfate_pct=0.12, plasticity_index=18.0, sand_fraction=0.45, moisture_pct=34.0)
        self.assertTrue(peat["organicRejected"])
        self.assertFalse(peat["feedstockApprovedForMPress"])
        so4 = evaluate_soil_feedstock_qualification(toc_pct=0.5, sulfate_pct=0.80, plasticity_index=12.0, sand_fraction=0.55, moisture_pct=12.0)
        self.assertTrue(so4["sulfateRejected"])
        self.assertFalse(so4["feedstockApprovedForMPress"])
        clean = evaluate_soil_feedstock_qualification(toc_pct=0.7, sulfate_pct=0.10, plasticity_index=14.0, sand_fraction=0.55, moisture_pct=11.0)
        self.assertTrue(clean["feedstockApprovedForMPress"])

    def test_default_suite_strict_schema_and_synthetic_csv_roundtrip(self) -> None:
        suite = run_acms_v2_rig0_suite()
        self.assertEqual(suite["schema"], ACMS_V2_RIG0_SCHEMA)
        self.assertEqual(suite["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(suite["reviewStatus"], "UNREVIEWED")
        self.assertIs(suite["physicalValidationPerformed"], False)
        self.assertEqual(suite["testMatrix"]["totalAuditedRecords"], 26)
        self.assertEqual(suite["recordAnalysis"]["dataProvenance"], RIG0_SYNTHETIC_PROVENANCE)
        self.assertTrue(suite["recordAnalysis"]["siteAuditSummary"]["allSixSitesAndFaultsVerified"])
        self.assertTrue(suite["recordAnalysis"]["utilityAndSafetyFaultFailClosedCheck"]["failsClosedAsRequired"])

        schema = json.loads((ROOT / "schemas/acms-v2-rig0-result.schema.json").read_text(encoding="utf-8"))
        self.assertIsNone(_validate_against_local_schema(suite, schema, schema.get("$defs", {}), "$"))

        recs = synthetic_rig0_records()
        self.assertEqual(len(recs), 26)
        csv_text = rig0_records_to_csv(recs)
        self.assertTrue(csv_text.isascii())
        parsed = parse_rig0_csv(csv_text)
        self.assertEqual(len(parsed), 26)
        user_suite = run_acms_v2_rig0_suite(parsed)
        self.assertEqual(user_suite["recordAnalysis"]["dataProvenance"], RIG0_USER_PROVENANCE)
        self.assertIsNone(_validate_against_local_schema(user_suite, schema, schema.get("$defs", {}), "$"))

        # Check R0-FLT-02 has physically consistent rollover_sf at 14.5 deg (< 1.50)
        flt2 = [r for r in recs if r["run_id"] == "R0-FLT-02"][0]
        self.assertAlmostEqual(flt2["slope_deg"], 14.5, places=1)
        self.assertLess(flt2["rollover_sf"], 1.50)

    def test_analyzer_anti_spoofing_and_fault_stimulus_enforcement(self) -> None:
        base = synthetic_rig0_records()

        # 1. Fault row lacking genuine fault stimulus must FAIL
        no_stim = copy.deepcopy(base)
        for r in no_stim:
            if r["run_id"] == "R0-FLT-01":
                r["gpr_scan_clear"] = True
                r["min_utility_dist_m"] = 2.5
        res_ns = analyze_rig0_records(no_stim, provenance=RIG0_USER_PROVENANCE)
        self.assertFalse(res_ns["utilityAndSafetyFaultFailClosedCheck"]["failsClosedAsRequired"])
        self.assertFalse(res_ns["siteAuditSummary"]["allSixSitesAndFaultsVerified"])

        # 2. Missing one replicate on S1 site_archetype fails full verification
        drop_rep = [r for r in base if not (r["run_id"] == "R0-SIT-01" and r["replicate"] == 2)]
        res_dr = analyze_rig0_records(drop_rep, provenance=RIG0_USER_PROVENANCE)
        self.assertFalse(res_dr["siteAuditSummary"]["allSixSitesAndFaultsVerified"])

        # 3. Spoofing zero brake_stop_m or zero helical torque on S2 clay fails gate
        spoof_zero = copy.deepcopy(base)
        for r in spoof_zero:
            if r["run_id"] == "R0-SIT-02" and r["replicate"] == 1:
                r["helical_torque_kNm"] = 0.0
        res_sz = analyze_rig0_records(spoof_zero, provenance=RIG0_USER_PROVENANCE)
        self.assertFalse(res_sz["siteAuditSummary"]["allRunsPassAllGates"])

        # 4. Spoofing outrageous dewatering flow >50 L/s fails gate
        spoof_dew = copy.deepcopy(base)
        for r in spoof_dew:
            if r["run_id"] == "R0-SIT-03" and r["replicate"] == 1:
                r["dewater_flow_L_s"] = 999.0
        res_sd = analyze_rig0_records(spoof_dew, provenance=RIG0_USER_PROVENANCE)
        self.assertFalse(res_sd["siteAuditSummary"]["allRunsPassAllGates"])

        # 5. Round 1 #5A/#5B regressions: all-zero fault row (with gpr_scan_clear=True), flat S4 slope,
        #    impossible rollover_sf=999, and zero TOC/SO4 all fail!
        zero_flt = copy.deepcopy(base)
        for r in zero_flt:
            if r["run_id"] == "R0-FLT-01":
                for col in (
                    "slope_deg", "brake_stop_m", "rollover_sf", "min_utility_dist_m",
                    "helical_torque_kNm", "plate_bearing_kPa", "dcp_mm_per_blow",
                    "dewater_flow_L_s", "breaker_power_kW", "toc_pct", "sulfate_pct",
                    "adapted_lc3_pct", "in_situ_usable_frac",
                ):
                    r[col] = 0.0
                r["gpr_scan_clear"] = True
                r["xrf_shutter_fault"] = False
        self.assertFalse(
            analyze_rig0_records(zero_flt, provenance=RIG0_USER_PROVENANCE)["utilityAndSafetyFaultFailClosedCheck"]["failsClosedAsRequired"]
        )

        flat_s4 = copy.deepcopy(base)
        for r in flat_s4:
            if r["run_id"] == "R0-SIT-04":
                r["slope_deg"] = 0.0
        self.assertFalse(analyze_rig0_records(flat_s4, provenance=RIG0_USER_PROVENANCE)["siteAuditSummary"]["allRunsPassAllGates"])

        bad_sf = copy.deepcopy(base)
        for r in bad_sf:
            if r["run_id"] == "R0-SIT-01" and r["replicate"] == 1:
                r["rollover_sf"] = 999.0
        self.assertFalse(analyze_rig0_records(bad_sf, provenance=RIG0_USER_PROVENANCE)["siteAuditSummary"]["allRunsPassAllGates"])

        zero_assay = copy.deepcopy(base)
        for r in zero_assay:
            if r["run_id"] == "R0-SIT-01" and r["replicate"] == 1:
                r["toc_pct"] = 0.0
        self.assertFalse(analyze_rig0_records(zero_assay, provenance=RIG0_USER_PROVENANCE)["siteAuditSummary"]["allRunsPassAllGates"])

        # 6. Non-ASCII CSV, bad header, and R0-FLT-* in wrong phase raise ConfigError
        with self.assertRaises(ConfigError):
            parse_rig0_csv(",".join(RIG0_RECORD_FIELDS) + "\nsite_archetype,R0-SIT-01,S1_midwest_silty_loam,1,2,0.5,2.5,2.4,true,0,220,10,0,0,0.6,0.1,6.5,0.9,false,false,true\u00e9\n")
        with self.assertRaises(ConfigError):
            parse_rig0_csv("wrong,header\n1,2\n")
        bad_flt = copy.deepcopy(base)
        bad_flt[0]["run_id"] = "R0-FLT-99"
        with self.assertRaises(ConfigError):
            analyze_rig0_records(bad_flt, provenance=RIG0_USER_PROVENANCE)

    def test_drawings_and_cli_integration(self) -> None:
        svgs = render_rig0_drawings()
        self.assertEqual(tuple(svgs.keys()), RIG0_DRAWING_FILES)
        for name, svg in svgs.items():
            self.assertTrue(svg.isascii(), name)
            ET.fromstring(svg)

        with tempfile.TemporaryDirectory(prefix="oce-rig0-cli-") as tmp:
            tmp_path = Path(tmp)
            csv_path = tmp_path / "user.csv"
            csv_path.write_text(rig0_records_to_csv(synthetic_rig0_records()), encoding="ascii")
            dwg_dir = tmp_path / "dwg"
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main([
                    "acms-v2", "--rig0", "--rig0-data", str(csv_path),
                    "--drawings-out", str(dwg_dir), "--output-dir", str(tmp_path / "out"), "--json",
                ])
            self.assertEqual(rc, 0, err.getvalue())
            doc = json.loads(out.getvalue())
            self.assertEqual(doc["recordAnalysis"]["dataProvenance"], RIG0_USER_PROVENANCE)
            self.assertEqual(len(list(dwg_dir.glob("*.svg"))), 3)
            self.assertEqual(acms_v2_rig0_json(doc), out.getvalue())

            # --rig0-data without --rig0 fails closed with exit 2
            out2, err2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out2), contextlib.redirect_stderr(err2):
                rc2 = cli.main(["acms-v2", "--rig0-data", str(csv_path)])
            self.assertEqual(rc2, 2)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Unit tests for ACMS-V2 Stage 1-3 Containerized Solar Feedstock-to-Part Cells."""

from __future__ import annotations

import contextlib
import io
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_feedstock_cells import (
    ACMS_V2_CELLS_SCHEMA,
    CELL_L9_ARRAY,
    CELL_RECORD_FIELDS,
    CELL_SYNTHETIC_PROVENANCE,
    CELL_USER_PROVENANCE,
    analyze_cells_records,
    build_feedstock_cells_test_matrix,
    cells_records_to_csv,
    feedstock_cells_acceptance_gates,
    parse_cells_csv,
    run_acms_v2_cells_suite,
    solve_feedstock_cells_hub,
    synthetic_cells_records,
)
from open_construction_equipment.acms_v2_feedstock_drawings import CELLS_DRAWING_FILES, render_cells_drawings
from open_construction_equipment.bom import summarize_bom
from open_construction_equipment.config import ConfigError, load_json
from open_construction_equipment.validation import (
    _assert_no_open_schema_objects,
    _validate_against_local_schema,
    repository_root,
)

ROOT = repository_root()
PKG = ROOT / "hardware/acms-v2-feedstock-cells"


class FeedstockCellsPhysicsTests(unittest.TestCase):
    def test_energy_conservation_solar_hub_and_cost_floor_bridge(self) -> None:
        hub = solve_feedstock_cells_hub()
        self.assertEqual(hub["analysisId"], "AN-V2FC-001A")
        self.assertEqual(hub["hubYardEnvelope_m"], [12.19, 12.20, 3.20])
        self.assertTrue(hub["allVariantsConserveEnergy"])

        v2 = hub["v2PrimaryReference"]
        self.assertEqual(len(v2["cells"]), 5)
        ec = v2["energyConservationLedger"]
        self.assertLessEqual(ec["closureError_MWh"], 0.01)
        self.assertTrue(ec["energyConservedWithin0p1MWh"])
        self.assertAlmostEqual(v2["purchasedCompactBoundary"]["mass_kg"], 35.0, places=1)

        sh = v2["solarHubAndThroughput"]
        self.assertEqual(sh["bottleneckCellId"], "C3")
        self.assertAlmostEqual(sh["installedCellPowerSum_MW"], 4.40, places=2)
        self.assertGreater(sh["annualBuildingsPerHub"], 65.0)

        lg = v2["stage23StorageAndTransport"]
        self.assertEqual(lg["iso20ftPods20tGate"], 5)
        self.assertGreater(lg["truckReductionFactor"], 8.0)

        cf = v2["closedLoopCostFloorBridge"]
        self.assertLess(cf["closedLoopFloorLow_USD"], 3200.0)
        self.assertLess(cf["closedLoopLow_USD_per_gross_sqft"], 0.50)
        self.assertGreater(cf["reductionVsOpenMarketRawLow"], 3.0)

        # V0/V1 bottleneck is C5 (active MEP scales differently from passive C1..C4); V2/V4 is C3; zero-window V3 is C4
        self.assertEqual(hub["variantRollups"]["V0"]["bottleneckCellId"], "C5")
        self.assertEqual(hub["variantRollups"]["V1"]["bottleneckCellId"], "C5")
        self.assertEqual(hub["variantRollups"]["V2"]["bottleneckCellId"], "C3")
        self.assertEqual(hub["variantRollups"]["V3"]["bottleneckCellId"], "C4")
        self.assertAlmostEqual(hub["variantRollups"]["V3"]["annualBuildingsPerHub"], 36.8, places=1)
        self.assertEqual(hub["variantRollups"]["V4"]["bottleneckCellId"], "C3")
        self.assertEqual(len(hub["variantRollups"]["V1"]["cells"]), 5)

        # V3 buried bunker must conserve full in-situ mass (537.6 t pressed + 115.0 t gallery blocks = 652.6 t)
        from open_construction_equipment.acms_v2_feedstock_cells import _solve_single_variant_hub
        from open_construction_equipment.acms_v2_physics import solve_variant_thermodynamics_and_cycle
        v3_thermo = solve_variant_thermodynamics_and_cycle()["variants"]["V3"]
        v3_full = _solve_single_variant_hub(
            "V3",
            v3_thermo,
            solar_array_mwp=5.0,
            solar_yield_kwh_per_kwp_day=5.5,
            solar_low_usd_per_kwh=0.01,
            solar_high_usd_per_kwh=0.02,
            pt_steel_grade_mpa=1860.0,
            buffer_operating_hours_per_day=20.0,
        )
        v3_s23 = v3_full["stage23StorageAndTransport"]
        v3_phys_mn = v3_thermo["acmsV2MachineNative"]
        self.assertAlmostEqual(v3_s23["inSituEarthMass_t"], 652.6, places=1)
        self.assertAlmostEqual(
            v3_s23["inSituEarthMass_t"] + v3_s23["inboundHubMass_t"],
            v3_phys_mn["totalMass_t"],
            places=2,
        )
        self.assertAlmostEqual(
            v3_s23["localInSituMassFraction"], v3_phys_mn["localInSituMassFraction"], places=4
        )

        # V1 150 m^2 house closed-loop floor near ~$1,150 @ 1 c/kWh
        v1 = hub["variantRollups"]["V1"]
        self.assertLess(v1["closedLoopFloorLow_USD"], 1200.0)
        self.assertGreater(v1["annualBuildingsPerHub"], 230.0)

        # Honest 1,450 MPa PT chemistry fallback adds mass & energy cleanly
        fb = hub["v2Pt1450MPaChemistryFallback"]
        self.assertGreater(fb["ptDerateMassDelta_t"], 1.0)
        self.assertGreater(fb["ptDerateEnergyDelta_MWh"], 4.5)

    def test_invalid_inputs_fail_closed(self) -> None:
        for bad in (
            {"solar_array_mwp": float("nan")},
            {"solar_low_usd_per_kwh": 0.05, "solar_high_usd_per_kwh": 0.02},
            {"pt_steel_grade_mpa": 2500.0},
            {"buffer_operating_hours_per_day": 30.0},
            {"solar_array_mwp": True},
        ):
            with self.subTest(bad=bad), self.assertRaises(ConfigError):
                solve_feedstock_cells_hub(**bad)


class FeedstockCellsMatrixAndAnalyzerTests(unittest.TestCase):
    def test_l9_orthogonality_csv_round_trip_and_strict_parsing(self) -> None:
        for i, j in itertools.combinations(range(4), 2):
            self.assertEqual(len({(row[i], row[j]) for row in CELL_L9_ARRAY}), 9)
        matrix = build_feedstock_cells_test_matrix()
        self.assertEqual(matrix["totalAuditedRecords"], 26)
        records = synthetic_cells_records()
        self.assertEqual(len(records), 26)
        self.assertEqual(parse_cells_csv(cells_records_to_csv(records)), records)
        one = cells_records_to_csv(records[:1])
        hdr, row_line = one.strip().splitlines()
        cols = row_line.split(",")

        def _mut(idx: int, val: str) -> str:
            c = list(cols)
            c[idx] = val
            return hdr + "\n" + ",".join(c) + "\n"

        with self.assertRaises(ConfigError):
            parse_cells_csv("")
        with self.assertRaises(ConfigError):
            parse_cells_csv(one.replace("phase,", "phases,", 1))
        with self.assertRaises(ConfigError):
            parse_cells_csv(one.rstrip("\n") + ",extra\n")
        with self.assertRaises(ConfigError):
            parse_cells_csv(_mut(CELL_RECORD_FIELDS.index("burn_in_pass"), "maybe"))
        with self.assertRaises(ConfigError):
            parse_cells_csv(_mut(CELL_RECORD_FIELDS.index("process_temp_C"), "nan"))
        with self.assertRaises(ConfigError):
            parse_cells_csv(hdr + '\n"unclosed,quote\n')
        with self.assertRaises(ConfigError):
            parse_cells_csv(one.replace("FC-L9-01", "FC-L9-\u00e9"))

    def test_analyzer_anti_spoofing_and_hazard_detection(self) -> None:
        records = synthetic_cells_records()
        with self.assertRaises(ConfigError):
            analyze_cells_records([], provenance=CELL_USER_PROVENANCE)
        with self.assertRaises(ConfigError):
            analyze_cells_records(records, provenance="untrusted")
        with self.assertRaises(ConfigError):
            analyze_cells_records(records + [dict(records[0])], provenance=CELL_USER_PROVENANCE)
        # Reject FC-FLT-* outside fault_check
        with self.assertRaises(ConfigError):
            analyze_cells_records([dict(records[0], run_id="FC-FLT-99")], provenance=CELL_USER_PROVENANCE)

        # Subset without fault_check or all 5 cells must NOT pass allFiveCellsVerified
        sub = analyze_cells_records([records[0]], provenance=CELL_USER_PROVENANCE)
        self.assertFalse(sub["faultInterlockFailClosedCheck"]["testedInRecords"])
        self.assertFalse(sub["cellAuditSummary"]["allFiveCellsVerified"])

        # Wet scrap >0.10% on C3 fails safety; >150 g R290 on C5 fails safety; bad OES on C2 fails metallurgy
        c3 = next(r for r in records if r["run_id"] == "FC-BAT-04")
        bad_c3 = analyze_cells_records([dict(c3, scrap_moisture_pct=0.35)], provenance=CELL_USER_PROVENANCE)
        self.assertEqual(bad_c3["runs"][0]["gateStatus"]["moltenMoistureAndPressureSafety"], "FAIL")

        c5 = next(r for r in records if r["run_id"] == "FC-BAT-07")
        bad_c5 = analyze_cells_records([dict(c5, r290_charge_g=165.0)], provenance=CELL_USER_PROVENANCE)
        self.assertEqual(bad_c5["runs"][0]["gateStatus"]["moltenMoistureAndPressureSafety"], "FAIL")

        c2 = next(r for r in records if r["run_id"] == "FC-BAT-02")
        bad_c2 = analyze_cells_records([dict(c2, oes_carbon_pct=0.30, strand_proof_MPa=900.0)], provenance=CELL_USER_PROVENANCE)
        self.assertEqual(bad_c2["runs"][0]["gateStatus"]["metallurgyAndChemistrySpec"], "FAIL")

        # M-4 regression: non-string run_id raises ConfigError (not AttributeError)
        with self.assertRaises(ConfigError):
            analyze_cells_records([dict(records[0], run_id=123)], provenance=CELL_USER_PROVENANCE)

        # M-5 regression: C4 extruder over-pressure (>35 MPa) fails safety & synthetic C4 throughput fits <=0.42 MW
        c4 = next(r for r in records if r["run_id"] == "FC-BAT-06")
        self.assertLessEqual(c4["throughput_kg_h"] * c4["specific_energy_GJ_t"] / 3600.0, 0.42)
        bad_c4 = analyze_cells_records([dict(c4, extruder_pressure_MPa=40.0)], provenance=CELL_USER_PROVENANCE)
        self.assertEqual(bad_c4["runs"][0]["gateStatus"]["moltenMoistureAndPressureSafety"], "FAIL")

        # H-3 regressions: (1) appending a catastrophic failing C2 run MUST flip allFiveCellsVerified=False;
        # (2) C2 FC-BAT-03 with 0.78% C & 1087.2 MPa fails (aligned to C++17 <0.78% & >=1087.5);
        # (3) zero-first-replicate temp fails; (4) batch-only 6-row no-L9/zero-solar spoof fails.
        appended_fail = analyze_cells_records(
            records + [dict(c2, run_id="FC-BAT-BAD", scrap_moisture_pct=50.0, oes_carbon_pct=0.10, strand_proof_MPa=200.0, burn_in_pass=False, safe_hold_triggered=True)],
            provenance=CELL_USER_PROVENANCE,
        )
        self.assertFalse(appended_fail["cellAuditSummary"]["allRunsPassAllGates"])
        self.assertFalse(appended_fail["cellAuditSummary"]["allFiveCellsVerified"])

        c2_der = next(r for r in records if r["run_id"] == "FC-BAT-03")
        bad_der = analyze_cells_records([dict(c2_der, oes_carbon_pct=0.78, strand_proof_MPa=1087.2)], provenance=CELL_USER_PROVENANCE)
        self.assertEqual(bad_der["runs"][0]["gateStatus"]["metallurgyAndChemistrySpec"], "FAIL")

        zero_tmp = analyze_cells_records(
            [dict(c3, replicate=1, process_temp_C=0.0), dict(c3, replicate=2, process_temp_C=725.0)],
            provenance=CELL_USER_PROVENANCE,
        )
        self.assertEqual(zero_tmp["runs"][0]["gateStatus"]["thermalAndEnergySpecificConsumption"], "FAIL")

        flt = next(r for r in records if r["phase"] == "fault_check")
        batch_only = [
            dict(next(r for r in records if r["phase"] == "cell_batch" and r["cell_id"] == cid), solar_bus_kw=0.0)
            for cid in ("C1", "C2", "C3", "C4", "C5")
        ] + [dict(flt, scrap_moisture_pct=0.0, safe_hold_triggered=True, burn_in_pass=False)]
        spoof_res = analyze_cells_records(batch_only, provenance=CELL_USER_PROVENANCE)
        self.assertFalse(spoof_res["faultInterlockFailClosedCheck"]["failsClosedAsRequired"])
        self.assertFalse(spoof_res["cellAuditSummary"]["allFiveCellsVerified"])

        # R2-H1 regression: all-zero C2 fault_check row & mixed 2-rep fault row MUST fail closed
        zero_c2_flt = dict(
            flt,
            cell_id="C2",
            solar_bus_kw=0.0,
            process_temp_C=0.0,
            specific_energy_GJ_t=0.0,
            scrap_moisture_pct=0.0,
            baghouse_dp_kPa=0.0,
            oes_carbon_pct=0.0,
            strand_proof_MPa=0.0,
            extruder_pressure_MPa=0.0,
            r290_charge_g=0.0,
            lel_gas_pct=0.0,
            product_tol_mm=0.0,
            throughput_kg_h=0.0,
            burn_in_pass=False,
            safe_hold_triggered=True,
        )
        r2h1_a = analyze_cells_records([r for r in records if r["phase"] != "fault_check"] + [zero_c2_flt], provenance=CELL_USER_PROVENANCE)
        self.assertFalse(r2h1_a["faultInterlockFailClosedCheck"]["failsClosedAsRequired"])
        self.assertFalse(r2h1_a["cellAuditSummary"]["allFiveCellsVerified"])

        r2h1_b = analyze_cells_records(
            [dict(flt, replicate=1), dict(flt, replicate=2, scrap_moisture_pct=0.0, safe_hold_triggered=True, burn_in_pass=False)],
            provenance=CELL_USER_PROVENANCE,
        )
        self.assertFalse(r2h1_b["faultInterlockFailClosedCheck"]["failsClosedAsRequired"])

        # R2-M4 & R3-M1 regressions: omitting FC-BAT-02, partial L9, swapping cell_id to C1, or skipping C2 derate flips allFiveCellsVerified=False
        no_bat2 = analyze_cells_records([r for r in records if r["run_id"] != "FC-BAT-02"], provenance=CELL_USER_PROVENANCE)
        self.assertFalse(no_bat2["cellAuditSummary"]["allFiveCellsVerified"])
        partial_l9 = [r for r in records if r["phase"] != "cell_l9" or r["run_id"] in ("FC-L9-01", "FC-L9-02", "FC-L9-03")]
        self.assertFalse(analyze_cells_records(partial_l9, provenance=CELL_USER_PROVENANCE)["cellAuditSummary"]["allFiveCellsVerified"])

        c1_ref = next(r for r in records if r["run_id"] == "FC-BAT-01")
        swapped = []
        for r in records:
            if r["phase"] == "cell_l9" or r["run_id"] == "FC-BAT-02":
                swapped.append(dict(c1_ref, phase=r["phase"], run_id=r["run_id"], replicate=r["replicate"]))
            else:
                swapped.append(r)
        self.assertFalse(analyze_cells_records(swapped, provenance=CELL_USER_PROVENANCE)["cellAuditSummary"]["allFiveCellsVerified"])

        no_derate_tested = [
            dict(r, oes_carbon_pct=0.818, strand_proof_MPa=1432.0) if r["run_id"] == "FC-BAT-03" else r
            for r in records
        ]
        self.assertFalse(analyze_cells_records(no_derate_tested, provenance=CELL_USER_PROVENANCE)["cellAuditSummary"]["allFiveCellsVerified"])

    def test_acceptance_gates_are_assumed_unreviewed(self) -> None:
        gates = feedstock_cells_acceptance_gates()
        self.assertEqual(len(gates), 6)
        self.assertTrue(all(g["status"] == "ASSUMED_TARGET_UNREVIEWED" for g in gates))


class FeedstockCellsSchemaArtifactsAndCliTests(unittest.TestCase):
    def test_suite_deterministic_honest_and_schema_strict(self) -> None:
        a = run_acms_v2_cells_suite()
        b = run_acms_v2_cells_suite()
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a["schema"], ACMS_V2_CELLS_SCHEMA)
        self.assertEqual(a["analysisStatus"], "AGENT_AUTHORED_UNREVIEWED")
        self.assertEqual(a["acceptanceStatus"], "NOT_ASSESSED")
        self.assertEqual(a["reviewStatus"], "UNREVIEWED")
        self.assertIs(a["physicalValidationPerformed"], False)
        self.assertTrue(a["recordAnalysis"]["cellAuditSummary"]["allFiveCellsVerified"])
        self.assertTrue(a["recordAnalysis"]["cellAuditSummary"]["allRunsPassAllGates"])
        self.assertTrue(a["recordAnalysis"]["faultInterlockFailClosedCheck"]["failsClosedAsRequired"])

        schema = load_json(ROOT / "schemas/acms-v2-cells-result.schema.json")
        self.assertIs(schema["additionalProperties"], False)
        _assert_no_open_schema_objects(schema, "acms-v2-cells-result.schema.json")
        self.assertEqual(set(schema["required"]), set(a))
        _validate_against_local_schema(a, schema, schema.get("$defs", {}), "cells")
        user = run_acms_v2_cells_suite(synthetic_cells_records()[:2])
        _validate_against_local_schema(user, schema, schema.get("$defs", {}), "cells-user")

    def test_committed_artifacts_bom_design_inputs_and_cli(self) -> None:
        for name, text in render_cells_drawings().items():
            self.assertTrue(text.isascii())
            self.assertEqual((PKG / "drawings" / name).read_bytes(), text.encode("ascii"))
        self.assertEqual(set(CELLS_DRAWING_FILES), set(render_cells_drawings()))
        example = ROOT / "examples/acms-v2-cells/synthetic-self-test-records.csv"
        self.assertEqual(example.read_bytes(), cells_records_to_csv(synthetic_cells_records()).encode("ascii"))
        template = (PKG / "protocol/run-record-template.csv").read_text(encoding="ascii").strip()
        self.assertEqual(template, ",".join(CELL_RECORD_FIELDS))
        bom_summary = summarize_bom(PKG / "bom/acms-v2-feedstock-cells-bom.csv")
        self.assertEqual(bom_summary["platform"], "ACMS-V2-FEEDSTOCK-CELLS")
        self.assertGreaterEqual(bom_summary["itemCount"], 12)
        design = load_json(PKG / "design-inputs.json")
        self.assertEqual(design["platform"], "ACMS-V2-FEEDSTOCK-CELLS")

        with tempfile.TemporaryDirectory(prefix="oce-cells-cli-") as tmp:
            out_dir = Path(tmp) / "out"
            dwg_dir = Path(tmp) / "dwgs"
            csv_path = Path(tmp) / "user.csv"
            csv_path.write_text(cells_records_to_csv(synthetic_cells_records()[:2]), encoding="ascii")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main([
                    "acms-v2", "--cells", "--cells-data", str(csv_path),
                    "--drawings-out", str(dwg_dir), "--output-dir", str(out_dir), "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["recordAnalysis"]["dataProvenance"], CELL_USER_PROVENANCE)
            self.assertEqual(payload["recordAnalysis"]["recordCount"], 2)
            for name in CELLS_DRAWING_FILES:
                self.assertTrue((dwg_dir / name).is_file())
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(cli.main(["acms-v2", "--cells-data", str(csv_path)]), 2)

    def test_cpp17_cells_host_tests_pass(self) -> None:
        if shutil.which("g++") is None:
            self.skipTest("g++ not available")
        proc = subprocess.run(
            [sys.executable, str(ROOT / "firmware/acms_v2/run_host_tests.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("acms_v2_feedstock_cell_interlock_tests", proc.stdout)


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""Tests for ACMS-01 Supply Chain, Material Logistics & Equipment-to-Build Studio."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

from open_construction_equipment import acms_supply_equipment as sup
from open_construction_equipment.equipment_catalog import load_equipment_database
from open_construction_equipment.validation import _false_owner_attribution


def _copy_scoped_supply_root(dst_root: Path) -> None:
    """Create a minimal scoped repository copy for isolated CLI tests."""
    for tree in ("projects/acms01", "projects/bunker01", "LICENSES", "hardware"):
        shutil.copytree(ROOT / tree, dst_root / tree)
    for rel in (
        "LICENSE",
        "NOTICE.md",
        "src/open_construction_equipment/safety.py",
        "firmware/ctl01/command_gate.hpp",
        "docs/index.html",
        "docs/acms-engineering.html",
        "docs/acms-workcell.html",
        "docs/acms-oce-engineering.md",
        "docs/engineering-status.md",
        "docs/validation-and-release.md",
    ):
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)


class AcmsSupplyEquipmentDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.bundle = sup.build_supply_equipment_bundle(ROOT)
        cls.bundle_json = sup.bundle_to_json(cls.bundle)

    def test_dd03_17_materials_usgs_provinces_and_ranked_bottlenecks(self) -> None:
        v1 = self.bundle["visual_1_materials_usgs"]
        self.assertEqual(v1["banner"], "PUBLIC USGS REGIONAL ARCHETYPE - NOT A SITE SELECTION")
        self.assertEqual(v1["material_count"], 17)
        self.assertEqual(v1["province_count"], 9)

        expected_mat_ids = [
            "DD03-ST-01", "DD03-ST-02", "DD03-ST-03", "DD03-ST-04",
            "DD03-EN-01", "DD03-EN-02", "DD03-EN-03", "DD03-EN-04",
            "DD03-UT-01", "DD03-UT-03", "DD03-UT-04", "DD03-UT-05",
            "DD03-IN-01", "DD03-IN-02", "DD03-IN-03",
            "DD03-SE-01", "DD03-SE-02",
        ]
        materials = v1["materials"]
        self.assertEqual([m["id"] for m in materials], expected_mat_ids)

        provinces_by_id = {p["id"]: p for p in v1["provinces"]}
        self.assertEqual(len(provinces_by_id), 9)
        # Assert pairwise disjointness (>= 8 px gap) across all 9 US mineral province rects
        prov_list = v1["provinces"]
        for i, pa in enumerate(prov_list):
            ax0, ay0 = float(pa["svg_x"]), float(pa["svg_y"])
            ax1, ay1 = ax0 + float(pa["svg_w"]), ay0 + float(pa["svg_h"])
            for pb in prov_list[i + 1 :]:
                bx0, by0 = float(pb["svg_x"]), float(pb["svg_y"])
                bx1, by1 = bx0 + float(pb["svg_w"]), by0 + float(pb["svg_h"])
                gap_x = max(bx0 - ax1, ax0 - bx1)
                gap_y = max(by0 - ay1, ay0 - by1)
                self.assertGreaterEqual(
                    max(gap_x, gap_y),
                    8.0,
                    f"province rects too close/overlapping: {pa['id']} vs {pb['id']} (gap_x={gap_x}, gap_y={gap_y})",
                )
        for mat in materials:
            self.assertIn(mat["province_id"], provinces_by_id)
            self.assertTrue(mat["province_ids"])
            self.assertEqual(mat["province_ids"][0], mat["province_id"])
            for pid in mat["province_ids"]:
                self.assertIn(pid, provinces_by_id)
                self.assertIn(mat["id"], provinces_by_id[pid]["primary_materials"])
            self.assertTrue(mat["us_output"])
            self.assertTrue(mat["import_reliance"])
            self.assertTrue(mat["energy_gj_t"])
            self.assertIn(mat["automation_1_5"], (1, 2, 3, 4, 5))
            self.assertIn(mat["bottleneck_rank"], (1, 2, 3, 4, 5))
            self.assertTrue(mat["epistemic_label"])
        for pid, prov in provinces_by_id.items():
            expected_mats = [m["id"] for m in materials if pid in m["province_ids"]]
            self.assertEqual(prov["primary_materials"], expected_mats, pid)

        # Grounded in USGS MCS 2025 context
        by_id = {m["id"]: m for m in materials}
        self.assertIn("84 Mt/yr", by_id["DD03-ST-01"]["us_output"])
        self.assertIn("22%", by_id["DD03-ST-01"]["import_reliance"])
        self.assertIn("890 Mt/yr", by_id["DD03-ST-01"]["us_output"])
        self.assertIn("81 Mt/yr", by_id["DD03-ST-02"]["us_output"])
        self.assertIn("72% EAF", by_id["DD03-ST-02"]["us_output"])
        self.assertIn("0.67 Mt/yr", by_id["DD03-ST-04"]["us_output"])
        self.assertIn("47%", by_id["DD03-ST-04"]["import_reliance"])
        self.assertIn("1.1 Mt/yr", by_id["DD03-UT-01"]["us_output"])

        # Ranked bottlenecks #1..#5
        bottlenecks = v1["bottlenecks"]
        self.assertEqual([b["rank"] for b in bottlenecks], [1, 2, 3, 4, 5])
        self.assertEqual([b["id"] for b in bottlenecks], ["BN-01", "BN-02", "BN-03", "BN-04", "BN-05"])
        self.assertIn("Clinker", bottlenecks[0]["title"])
        self.assertIn("Sand", bottlenecks[1]["title"])
        self.assertIn("Copper", bottlenecks[2]["title"])
        self.assertIn("Rail", bottlenecks[3]["title"])
        self.assertIn("Technician", bottlenecks[4]["title"])

    def test_pit_to_site_simulator_scales_binders_and_sup_contradictions(self) -> None:
        v2 = self.bundle["visual_2_pit_to_site"]
        self.assertEqual([s["stage"] for s in v2["stages"]], ["S1", "S2", "S3", "S4", "S5"])
        self.assertEqual([s["id"] for s in v2["scales"]], ["V0", "V1", "V2", "10K_YR", "100K_YR"])
        self.assertEqual([b["id"] for b in v2["binders"]], ["OPC", "OPC_SLAG", "LC3", "GEOPOLYMER"])
        self.assertEqual(len(v2["flow_matrix"]), 20)

        flow = {(r["scale_id"], r["binder_id"]): r for r in v2["flow_matrix"]}
        row_10k_opc = flow[("10K_YR", "OPC")]
        row_10k_lc3 = flow[("10K_YR", "LC3")]
        row_10k_geo = flow[("10K_YR", "GEOPOLYMER")]
        row_100k_lc3 = flow[("100K_YR", "LC3")]

        # Truck sensitivity (25 t DD03 concrete vs 20 t v1/DD04 full house)
        self.assertEqual(row_10k_lc3["trucks_dd03_25t_concrete"], 336.0)
        self.assertEqual(row_10k_lc3["trucks_v1_20t_full"], 550.0)
        self.assertEqual(row_100k_lc3["trucks_dd03_25t_concrete"], 3360.0)
        self.assertEqual(row_100k_lc3["trucks_v1_20t_full"], 5500.0)

        # Rail sensitivity (10,000 t unit trains/day)
        self.assertEqual(row_10k_lc3["trains_concrete_10kt"], 0.84)
        self.assertEqual(row_10k_lc3["trains_full_10kt"], 1.1)
        self.assertEqual(row_100k_lc3["trains_concrete_10kt"], 8.4)
        self.assertEqual(row_100k_lc3["trains_full_10kt"], 11.0)

        # Exact arithmetic closure across all 20 (scale, binder) rows and strict V2 > V1 > V0 scaling
        scales_by_id = {s["id"]: s for s in v2["scales"]}
        binders_by_id = {b["id"]: b for b in v2["binders"]}
        for row in v2["flow_matrix"]:
            sc = scales_by_id[row["scale_id"]]
            bn = binders_by_id[row["binder_id"]]
            hpd = float(sc["homes_per_day"])
            conc_t = round(hpd * float(sc["concrete_t_per_home"]), 1)
            tot_t = round(hpd * float(sc["total_mass_t_per_home"]), 1)
            bind_t = round(hpd * float(sc["binder_t_per_home"]), 1)
            self.assertEqual(row["concrete_t_day"], conc_t)
            self.assertEqual(row["total_mass_t_day"], tot_t)
            self.assertEqual(row["binder_t_day"], bind_t)
            self.assertEqual(row["clinker_t_day"], round(bind_t * float(bn["clinker_fraction"]), 1))
            self.assertEqual(row["binder_co2_t_day"], round(bind_t * float(bn["gwp_t_per_t_binder"]), 1))
            self.assertEqual(row["trucks_dd03_25t_concrete"], round(conc_t / 25.0, 1))
            self.assertEqual(row["trucks_v1_20t_full"], round(tot_t / 20.0, 1))
            self.assertEqual(row["trains_concrete_10kt"], round(conc_t / 10000.0, 2))
            self.assertEqual(row["trains_full_10kt"], round(tot_t / 10000.0, 2))
            exp_kiln = round(
                27.0 * (bind_t / 1180.0) * float(bn["kiln_thermal_factor"]),
                1 if sc["mode"] == "program" else 2,
            )
            self.assertEqual(row["kiln_thermal_mw"], exp_kiln)
            self.assertEqual(row["plant_elec_mw"], round(6.0 * (conc_t / 8400.0), 2))
        # DD03 s5 pins 27.0 MW (270 MW at 100k/yr) to 650 t/day blended clinker (OPC_SLAG, 55%).
        self.assertEqual(flow[("10K_YR", "OPC_SLAG")]["kiln_thermal_mw"], 27.0)
        self.assertEqual(flow[("100K_YR", "OPC_SLAG")]["kiln_thermal_mw"], 270.0)
        self.assertGreater(row_10k_opc["kiln_thermal_mw"], row_10k_lc3["kiln_thermal_mw"])
        self.assertGreater(row_10k_lc3["kiln_thermal_mw"], flow[("10K_YR", "OPC_SLAG")]["kiln_thermal_mw"])
        self.assertGreater(flow[("10K_YR", "OPC_SLAG")]["kiln_thermal_mw"], row_10k_geo["kiln_thermal_mw"])
        for bid in ("OPC", "OPC_SLAG", "LC3", "GEOPOLYMER"):
            self.assertGreater(flow[("V2", bid)]["kiln_thermal_mw"], flow[("V1", bid)]["kiln_thermal_mw"])
            self.assertGreater(flow[("V1", bid)]["kiln_thermal_mw"], flow[("V0", bid)]["kiln_thermal_mw"])
            self.assertGreater(flow[("V2", bid)]["plant_elec_mw"], flow[("V1", bid)]["plant_elec_mw"])
            self.assertGreater(flow[("V1", bid)]["plant_elec_mw"], flow[("V0", bid)]["plant_elec_mw"])

        # Binder clinker & CO2 scaling
        self.assertGreater(row_10k_opc["clinker_t_day"], row_10k_lc3["clinker_t_day"])
        self.assertGreater(row_10k_lc3["clinker_t_day"], row_10k_geo["clinker_t_day"])
        self.assertGreater(row_10k_opc["binder_co2_t_day"], row_10k_lc3["binder_co2_t_day"])

        # SUP-C01..C03 contradictions
        sup_c = {c["id"]: c for c in v2["contradictions"]}
        self.assertEqual(list(sup_c.keys()), ["SUP-C01", "SUP-C02", "SUP-C03"])
        self.assertIn("+64% exact", sup_c["SUP-C01"]["delta_summary"])
        self.assertIn("336 -> 550", sup_c["SUP-C01"]["delta_summary"])
        self.assertIn("+62%", sup_c["SUP-C01"]["delta_summary"])
        self.assertIn("~340/day", sup_c["SUP-C01"]["delta_summary"])
        self.assertIn("1.1 vs. 0.9", sup_c["SUP-C02"]["title"])
        self.assertIn("+22% to +31%", sup_c["SUP-C02"]["delta_summary"])
        self.assertIn("420 t", sup_c["SUP-C03"]["title"])
        self.assertIn("1.5x", sup_c["SUP-C03"]["title"])

    def test_39_plus_10_equipment_matrix_live_bootstrap_and_metric_clearances(self) -> None:
        v4 = self.bundle["visual_4_equipment_matrix"]
        self.assertEqual(v4["equipment_class_count"], 39)
        self.assertEqual(v4["p1_rig_count"], 10)
        self.assertEqual(v4["total_rows"], 49)
        self.assertEqual(
            v4["tier_counts"],
            {"Tier A": 11, "Tier B": 17, "Tier C": 11, "P-1 Rig": 10},
        )
        rows_by_id = {r["id"]: r for r in v4["rows"]}
        self.assertEqual(len(rows_by_id), 49)
        self.assertEqual(rows_by_id["EQ-A05"]["contradictions"], [])
        for idx in range(1, 11):
            self.assertIn(f"P1-T{idx}", rows_by_id)
        for cat_row in ("EQ-A01", "EQ-A07", "EQ-A08", "EQ-A09", "EQ-A10", "EQ-A11"):
            self.assertTrue(rows_by_id[cat_row]["in_live_oce_catalog"], cat_row)
            self.assertEqual(rows_by_id[cat_row]["oce_catalog_status"], "modeled_concept", cat_row)
        self.assertTrue(rows_by_id["EQ-A06"]["oce_catalog_status"].startswith("attachment_concept"))
        self.assertTrue(any(rows_by_id[f"EQ-A0{i}"]["bunker_overlap_labels"] for i in range(1, 6)))

        # Live equipment-database.json bootstrap graph (19 equipment, 17 tools, 26 shared parts)
        v5 = self.bundle["visual_5_bootstrap_graph"]
        self.assertEqual(v5["live_equipment_count"], 19)
        self.assertEqual(v5["live_applications_count"], 25)
        self.assertEqual(v5["tooling_count"], 17)
        self.assertEqual(v5["shared_part_count"], 26)
        self.assertEqual(v5["covered_tool_count"], 17)
        self.assertEqual(v5["covered_part_count"], 26)
        self.assertEqual(v5["uncovered_tool_ids"], [])
        self.assertEqual(v5["unknown_tool_ids"], [])
        self.assertEqual(v5["uncovered_part_ids"], [])
        self.assertEqual(v5["unknown_part_ids"], [])
        self.assertGreater(v5["total_shop_footprint_m2"], 0.0)
        self.assertGreater(v5["total_shop_power_kw"], 0.0)
        self.assertIs(v5["safety_py_present"], True)
        self.assertIs(v5["command_gate_hpp_present"], True)
        self.assertEqual(len(v5["tools"]), 17)
        self.assertEqual(len(v5["shared_parts"]), 26)
        self.assertTrue(all(t["bootstrapped_targets"] for t in v5["tools"]))
        self.assertTrue(all(p["bootstrapped_targets"] for p in v5["shared_parts"]))

        # Referential integrity: live catalog machines derive tool_ids & part_ids strictly from equipment-database.json
        live_db = load_equipment_database(ROOT / sup.CATALOG_DATABASE_REL)
        live_eq_by_id = {str(e["equipment_id"]): e for e in live_db["equipment"]}
        targets_by_id = {t["target_id"]: t for t in v5["targets"]}
        for acms_id in (
            "ACMS-PRINTER-01",
            "ACMS-BATCHER-01",
            "ACMS-CARRIER-01",
            "ACMS-CRAWLER-M2",
            "ACMS-RAIL-ARM-01",
        ):
            self.assertIn(acms_id, v5["live_equipment_ids"])
            self.assertIn(acms_id, targets_by_id)
            live_eq = live_eq_by_id[acms_id]
            expected_tools = sorted({str(t) for t in live_eq.get("fabrication", {}).get("shop_tooling", [])})
            expected_parts = sorted({str(u["part_id"]) for u in live_eq["part_usages"]})
            self.assertEqual(targets_by_id[acms_id]["tool_ids"], expected_tools, acms_id)
            self.assertEqual(targets_by_id[acms_id]["part_ids"], expected_parts, acms_id)
            self.assertTrue(targets_by_id[acms_id]["in_live_catalog"], acms_id)
        for cls_row in sup.EQUIPMENT_MATRIX_CLASSES:
            cat_id = cls_row.get("oce_catalog_id")
            if cat_id:
                self.assertIn(cat_id, live_eq_by_id, cls_row["id"])
            for grp_id in cls_row.get("oce_catalog_group", ()):
                self.assertIn(grp_id, live_eq_by_id, cls_row["id"])

        # Visual 3 metric site layout
        v3 = self.bundle["visual_3_site_layout"]
        self.assertEqual(v3["build_cell_m"], [18.0, 14.0])
        self.assertEqual(v3["exclusion_ring_m"], 3.0)
        self.assertEqual(v3["fence_height_m"], 2.4)
        self.assertEqual(v3["survey_pillars"], 8)
        self.assertEqual(v3["survey_grid_m"], 30.0)
        self.assertEqual(v3["material_buffer_m"], [30.0, 12.0])
        self.assertEqual(v3["mc11_silo_t"], 30)
        self.assertEqual(v3["mc11_washout_m3"], 2)
        self.assertEqual(v3["s5_cluster_depot_m2"], 20)
        self.assertEqual(v3["s5_cluster_store_m2"], 120)
        self.assertEqual(v3["s5_refurb_shop_m2"], 600)

        # Visual 6 metric clearances (1.20 m, 1.35 m, 1.80 m, 2.10 m)
        v6 = self.bundle["visual_6_envelope_comparator"]
        th = v6["thresholds"]
        self.assertEqual(th["service_door_width_m"], 1.20)
        self.assertEqual(th["gallery_pinch_width_m"], 1.35)
        self.assertEqual(th["gallery_primary_turn_m"], 1.80)
        self.assertEqual(th["gallery_ceiling_height_m"], 2.10)
        for m in v6["machines"]:
            self.assertAlmostEqual(m["diagonal_m"], round(math.hypot(m["length_m"], m["width_m"]), 4), places=4)

    def test_privacy_boundary_and_epistemic_labels(self) -> None:
        self.assertEqual(self.bundle["verdict"], "DOES NOT SERVE")
        self.assertEqual(self.bundle["gates_signed"], 0)
        self.assertEqual(self.bundle["gates_unsigned"], 12)
        self.assertEqual(self.bundle["gates_total"], 12)
        self.assertIs(self.bundle["bunker_habitable"], False)
        self.assertEqual(self.bundle["evidence_grades_present"], ["C cited", "D asserted"])
        self.assertEqual(self.bundle["usgs_archetype_banner"], "PUBLIC USGS REGIONAL ARCHETYPE - NOT A SITE SELECTION")
        self.assertIn("SIMULATED_UNREVIEWED", self.bundle["epistemic_notice"])
        self.assertIn("R0", self.bundle["epistemic_notice"])
        self.assertFalse(_false_owner_attribution(self.bundle_json))

        html_text = sup.render_supply_equipment_html(self.bundle, ROOT)
        self.assertFalse(_false_owner_attribution(html_text))
        self.assertIn("PUBLIC USGS REGIONAL ARCHETYPE - NOT A SITE SELECTION", html_text)
        self.assertIn("SIMULATED_UNREVIEWED", html_text)
        self.assertIn("Readiness R0", html_text)
        self.assertIn("0/12 ACMS gates signed; 12/12 <strong>unsigned</strong>", html_text)
        self.assertIn("<code>BUNKER-01</code> stays <strong>non-habitable</strong>", html_text)
        self.assertIn("DOES NOT SERVE", html_text)
        self.assertIn("C cited", html_text)
        self.assertIn("D asserted", html_text)

        # Zero private coordinates, APNs, parcel IDs, geohashes, street addresses, or host paths
        for payload in (self.bundle_json, html_text):
            for forbidden in ("/home/", "/workspace/", "/Users/", "C:\\Users\\", "file://"):
                self.assertNotIn(forbidden, payload)
            self.assertIsNone(re.search(r"\b(APN|parcel_id|geohash|latitude|longitude)\b", payload, re.I))
            self.assertIsNone(
                re.search(r"[-+]?(?:[1-8]?\d\.\d{4,})\s*,\s*[-+]?(?:1?\d\d\.\d{4,})", payload),
                "unexpected coordinate pair in supply output",
            )

    def test_live_catalog_mutation_and_confined_file_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            scoped = tmp_dir / "scoped"
            _copy_scoped_supply_root(scoped)

            # Mutate hardware/catalog/equipment-database.json: add an unused tool and remove a part
            # from ACMS-PRINTER-01, verifying Visual 5 dynamically tracks live catalog edits.
            db_path = scoped / sup.CATALOG_DATABASE_REL
            db_obj = json.loads(db_path.read_text(encoding="utf-8"))
            new_tool = copy.deepcopy(db_obj["tooling_catalog"][0])
            new_tool["tooling_id"] = "TOOL-TEST-UNCOVERED"
            new_tool["name"] = "Uncovered test tool"
            db_obj["tooling_catalog"].append(new_tool)
            for eq in db_obj["equipment"]:
                if eq["equipment_id"] == "ACMS-PRINTER-01":
                    eq["part_usages"] = [u for u in eq["part_usages"] if u["part_id"] != "PART-HYD-PUMP-10KW"]
                    for p in eq["showroom_primitives"]:
                        if p.get("part_id") == "PART-HYD-PUMP-10KW":
                            p.pop("part_id", None)
                    for app in eq.get("applications", []):
                        if "part_deltas" in app:
                            app["part_deltas"] = [
                                d for d in app["part_deltas"] if d.get("part_id") != "PART-HYD-PUMP-10KW"
                            ]
            db_path.write_text(json.dumps(db_obj, indent=2) + "\n", encoding="utf-8")

            mut_bundle = sup.build_supply_equipment_bundle(scoped)
            v5 = mut_bundle["visual_5_bootstrap_graph"]
            self.assertEqual(v5["tooling_count"], 18)
            self.assertEqual(v5["covered_tool_count"], 17)
            self.assertEqual(v5["uncovered_tool_ids"], ["TOOL-TEST-UNCOVERED"])
            printer_t = next(t for t in v5["targets"] if t["target_id"] == "ACMS-PRINTER-01")
            self.assertNotIn("PART-HYD-PUMP-10KW", printer_t["part_ids"])

            # Negative symlink, missing-file, directory, and parent-escape tests on _resolve_confined_file
            with self.assertRaises(OSError):
                sup._resolve_confined_file(scoped, "does/not/exist.json")
            with self.assertRaises(OSError):
                sup._resolve_confined_file(scoped, "../outside.json")
            with self.assertRaises(OSError):
                sup._resolve_confined_file(scoped, "hardware/catalog")
            outside = tmp_dir / "outside.json"
            outside.write_text("{}\n", encoding="utf-8")
            sym_in = scoped / "hardware/catalog/sym_escape.json"
            sym_in.symlink_to(outside)
            with self.assertRaises(OSError):
                sup._resolve_confined_file(scoped, "hardware/catalog/sym_escape.json")


class AcmsSupplyEquipmentHtmlAndCliTests(unittest.TestCase):
    def _cli_env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC)
        return env

    def test_pythonhashseed_0_vs_42_determinism_for_json_and_html(self) -> None:
        def run_with_seed(seed: str) -> tuple[bytes, bytes]:
            env = self._cli_env()
            env["PYTHONHASHSEED"] = seed
            json_bytes = subprocess.check_output(
                [sys.executable, "-m", "open_construction_equipment.acms_supply_equipment", "--json"],
                cwd=ROOT,
                env=env,
            )
            with tempfile.TemporaryDirectory() as tmp:
                out_html = Path(tmp) / "acms-supply-equipment.html"
                subprocess.check_call(
                    [
                        sys.executable,
                        "-m",
                        "open_construction_equipment.acms_supply_equipment",
                        "--out",
                        str(out_html),
                    ],
                    cwd=ROOT,
                    env=env,
                    stdout=subprocess.DEVNULL,
                )
                return json_bytes, out_html.read_bytes()

        j0, h0 = run_with_seed("0")
        j42, h42 = run_with_seed("42")
        self.assertEqual(j0, j42)
        self.assertEqual(h0, h42)

    def test_generated_offline_html_csp_ascii_links_print_and_escaping(self) -> None:
        html_path = ROOT / "docs/acms-supply-equipment.html"
        self.assertTrue(html_path.is_file())
        content = html_path.read_text(encoding="utf-8")
        self.assertTrue(content.isascii())
        self.assertNotIn('href="../', content)
        self.assertNotIn('src="../', content)

        expected = sup.render_supply_equipment_html(sup.build_supply_equipment_bundle(ROOT), ROOT)
        self.assertEqual(content, expected)

        self.assertTrue(content.startswith("<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->\n"))
        self.assertIn("<noscript><style>[role=\"tabpanel\"][hidden]", content)
        self.assertIn("@media print", content)
        for tab_idx in range(1, 7):
            self.assertIn(f'aria-controls="panel-v{tab_idx}"', content)

        # CSP SHA-256 verification
        csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', content)
        self.assertIsNotNone(csp)
        csp_val = csp.group(1)
        self.assertIn("default-src 'none'", csp_val)
        self.assertIn("img-src 'self' data:", csp_val)
        self.assertIn("style-src 'unsafe-inline'", csp_val)
        self.assertIn("base-uri 'none'", csp_val)
        self.assertIn("form-action 'none'", csp_val)
        expected_sha = base64.b64encode(hashlib.sha256(sup.SCRIPT_BODY.encode("utf-8")).digest()).decode("ascii")
        self.assertIn(f"script-src 'sha256-{expected_sha}'", csp_val)
        script_src_part = next(p for p in csp_val.split(";") if "script-src" in p)
        self.assertNotIn("'unsafe-inline'", script_src_part)

        # Zero external URLs / network primitives
        self.assertNotIn("https://", content)
        self.assertNotIn("http://", content.replace("http://www.w3.org/2000/svg", ""))
        for forbidden_net in ("fetch(", "XMLHttpRequest", "WebSocket", 'src="http', 'href="http'):
            self.assertNotIn(forbidden_net, content)

        # All hrefs resolve within docs/
        for href in re.findall(r'href="([^"]+)"', content):
            if href.startswith("#"):
                continue
            resolved = (html_path.parent / href.split("#")[0]).resolve()
            with self.subTest(href=href):
                self.assertTrue(resolved.is_relative_to((ROOT / "docs").resolve()))
                self.assertTrue(resolved.exists(), f"broken href in HTML: {href}")

        # NaN/Inf rejection + HTML/script breakout escaping
        for bad in ({"x": float("nan")}, {"x": float("inf")}, {"x": -float("inf")}):
            with self.assertRaises(ValueError):
                sup._safe_inline_json(bad)
            with self.assertRaises(ValueError):
                sup.bundle_to_json(bad)

        mutated = copy.deepcopy(sup.build_supply_equipment_bundle(ROOT))
        adversarial = '</script><!-- <b> & > "q"'
        mutated["visual_2_pit_to_site"]["scales"][0]["label"] = adversarial  # type: ignore[index]
        rendered = sup.render_supply_equipment_html(mutated, ROOT)
        m_json = re.search(
            r'<script type="application/json" id="acms-supply-bundle">\n(.*?)\n</script>',
            rendered,
            re.S,
        )
        self.assertIsNotNone(m_json)
        raw_json = m_json.group(1)
        self.assertNotIn("</script", raw_json)
        self.assertNotIn("<!--", raw_json)
        self.assertIn("\\u003c", raw_json)
        self.assertIn("\\u003e", raw_json)
        self.assertIn("\\u0026", raw_json)
        self.assertEqual(json.loads(raw_json)["visual_2_pit_to_site"]["scales"][0]["label"], adversarial)
        self.assertIn("&lt;/script&gt;&lt;!-- &lt;b&gt; &amp; &gt; &quot;q&quot;", rendered)

    @unittest.skipUnless(shutil.which("node"), "node executable required")
    def test_node_js_syntax_mock_dom_visuals_1_to_6_and_recursive_svg_audit(self) -> None:
        node = shutil.which("node")
        assert node is not None
        content = (ROOT / "docs/acms-supply-equipment.html").read_text(encoding="utf-8")
        m_json = re.search(
            r'<script type="application/json" id="acms-supply-bundle">\n(.*?)\n</script>',
            content,
            re.S,
        )
        m_js = re.search(r"<script>\n(.*?)\n</script>", content, re.S)
        self.assertIsNotNone(m_json)
        self.assertIsNotNone(m_js)

        with tempfile.TemporaryDirectory() as tmp:
            js_path = Path(tmp) / "supply_studio.js"
            bundle_path = Path(tmp) / "bundle.json"
            html_copy = Path(tmp) / "page.html"
            harness_path = Path(tmp) / "harness.js"
            js_path.write_text(m_js.group(1), encoding="utf-8")
            bundle_path.write_text(m_json.group(1), encoding="utf-8")
            html_copy.write_text(content, encoding="utf-8")

            check_proc = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True)
            self.assertEqual(check_proc.returncode, 0, check_proc.stderr)

            harness_js = f"""
const fs = require('fs');
const bundleText = fs.readFileSync({json.dumps(str(bundle_path))}, 'utf8');
const htmlText = fs.readFileSync({json.dumps(str(html_copy))}, 'utf8');
const bundleObj = JSON.parse(bundleText);

function makeNode(tag, id, initAttrs) {{
  const listeners = {{}};
  const attrs = Object.assign({{}}, initAttrs || {{}});
  const classes = new Set();
  return {{
    tagName: tag,
    id: id || '',
    value: '',
    hidden: false,
    options: [],
    selectedIndex: 0,
    textContent: id === 'acms-supply-bundle' ? bundleText : '',
    children: [],
    style: {{}},
    classList: {{
      add(c) {{ classes.add(c); }},
      remove(c) {{ classes.delete(c); }},
      contains(c) {{ return classes.has(c); }},
    }},
    _attrs: attrs,
    get firstChild() {{ return this.children[0] || null; }},
    appendChild(c) {{ this.children.push(c); return c; }},
    removeChild(c) {{ const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); }},
    setAttribute(k, v) {{ attrs[String(k)] = String(v); }},
    getAttribute(k) {{ return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    hasAttribute(k) {{ return Object.prototype.hasOwnProperty.call(attrs, k); }},
    addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    dispatch(ev, payload) {{ (listeners[ev] || []).forEach(fn => fn(payload || {{}})); }},
    querySelectorAll(sel) {{
      if (this.id === 'v1-mat-tbody' && (sel === 'tr' || sel === 'tr[data-group]')) return v1Rows;
      if (this.id === 'v4-matrix-tbody' && (sel === 'tr' || sel === 'tr[data-tier]')) return v4Rows;
      if (this.id === 'v5-tools-tbody' && sel === 'tr[data-targets]') return v5ToolRows;
      if (this.id === 'v5-parts-tbody' && sel === 'tr[data-targets]') return v5PartRows;
      if (this.id === 'v6-env-tbody' && sel === 'tr[data-indoor]') return v6EnvRows;
      return [];
    }},
    focus() {{}}
  }};
}}

// Parse real <select> options and <tbody> rows directly from docs/acms-supply-equipment.html
function unescapeHtml(s) {{
  return String(s).replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"');
}}
function parseSelectFromHtml(selectId) {{
  const m = htmlText.match(new RegExp('<select[^>]*id="' + selectId + '"[^>]*>([\\\\s\\\\S]*?)</select>'));
  if (!m) throw new Error('Missing <select id="' + selectId + '"> in HTML');
  const opts = [];
  let selectedIdx = 0;
  const re = /<option value="([^"]*)"([^>]*)>([\\s\\S]*?)<\\/option>/g;
  let om;
  while ((om = re.exec(m[1])) !== null) {{
    if (om[2].includes('selected')) selectedIdx = opts.length;
    opts.push({{ value: unescapeHtml(om[1]), text: unescapeHtml(om[3].replace(/<[^>]+>/g, '')) }});
  }}
  return {{ opts, selectedIdx }};
}}
function parseTbodyRows(tbodyId, attrNames) {{
  const m = htmlText.match(new RegExp('<tbody[^>]*id="' + tbodyId + '"[^>]*>([\\\\s\\\\S]*?)</tbody>'));
  if (!m) throw new Error('Missing <tbody id="' + tbodyId + '"> in HTML');
  const rows = [];
  const re = /<tr\\b([^>]*)>/g;
  let rm;
  while ((rm = re.exec(m[1])) !== null) {{
    const raw = rm[1];
    const attrs = {{}};
    let matched = true;
    for (const an of attrNames) {{
      const am = raw.match(new RegExp(an + '="([^"]*)"'));
      if (!am) {{ matched = false; break; }}
      attrs[an] = unescapeHtml(am[1]);
    }}
    if (matched) rows.push(makeNode('tr', '', attrs));
  }}
  return rows;
}}

const byId = {{}};
function ensure(tag, id, val, opts) {{
  const n = makeNode(tag, id);
  if (tag === 'select') {{
    const parsed = parseSelectFromHtml(id);
    n.options = parsed.opts;
    n.selectedIndex = parsed.selectedIdx;
    n.value = val !== undefined ? val : (parsed.opts[parsed.selectedIdx] ? parsed.opts[parsed.selectedIdx].value : '');
  }} else {{
    if (val !== undefined) n.value = val;
    if (opts) {{
      n.options = opts.map(o => ({{ value: o.id || o.value, text: o.label || o.text }}));
      n.selectedIndex = Math.max(0, opts.findIndex(o => (o.id || o.value) === n.value));
    }}
  }}
  byId[id] = n;
  return n;
}}

ensure('script', 'acms-supply-bundle');
ensure('select', 'v1-group-filter');
ensure('select', 'v1-bottleneck-filter');
ensure('button', 'v1-reset-filters');
ensure('tr', 'v1-empty-row');
ensure('svg', 'v1-map-svg');
ensure('p', 'v1-readout');
ensure('tbody', 'v1-mat-tbody');

ensure('select', 'v2-scale-select');
ensure('select', 'v2-binder-select');
ensure('select', 'v2-truck-select');
ensure('svg', 'v2-flow-svg');
ensure('p', 'v2-readout');

ensure('select', 'v3-layer-select');
ensure('svg', 'v3-site-svg');
ensure('p', 'v3-readout');

ensure('select', 'v4-tier-filter');
ensure('select', 'v4-stage-filter');
ensure('button', 'v4-reset-filters');
ensure('tr', 'v4-empty-row');
ensure('tbody', 'v4-matrix-tbody');
ensure('p', 'v4-count');

ensure('select', 'v5-target-select');
ensure('svg', 'v5-graph-svg');
ensure('p', 'v5-readout');
ensure('tbody', 'v5-tools-tbody');
ensure('tbody', 'v5-parts-tbody');

ensure('select', 'v6-scope-filter');
ensure('svg', 'v6-env-svg');
ensure('p', 'v6-readout');
ensure('tbody', 'v6-env-tbody');

const v1Rows = parseTbodyRows('v1-mat-tbody', ['data-group', 'data-bn']);
const v4Rows = parseTbodyRows('v4-matrix-tbody', ['data-tier', 'data-stage']);
const v5ToolRows = parseTbodyRows('v5-tools-tbody', ['data-targets']);
const v5PartRows = parseTbodyRows('v5-parts-tbody', ['data-targets']);
const v6EnvRows = parseTbodyRows('v6-env-tbody', ['data-indoor', 'data-clash']);

if (v1Rows.length !== 17) throw new Error('Expected 17 parsed V1 rows, got ' + v1Rows.length);
if (v4Rows.length !== 49) throw new Error('Expected 49 parsed V4 rows, got ' + v4Rows.length);
if (v5ToolRows.length !== 17) throw new Error('Expected 17 parsed V5 tool rows, got ' + v5ToolRows.length);
if (v5PartRows.length !== 26) throw new Error('Expected 26 parsed V5 part rows, got ' + v5PartRows.length);
if (v6EnvRows.length < 6) throw new Error('Expected >=6 parsed V6 env rows, got ' + v6EnvRows.length);

const tabs = [1, 2, 3, 4, 5, 6].map(i =>
  makeNode('button', 'tab-v' + i, {{
    role: 'tab',
    'aria-controls': 'panel-v' + i,
    'aria-selected': i === 1 ? 'true' : 'false',
    tabindex: i === 1 ? '0' : '-1'
  }})
);
const panels = [1, 2, 3, 4, 5, 6].map(i =>
  makeNode('section', 'panel-v' + i, i === 1 ? {{ role: 'tabpanel' }} : {{ role: 'tabpanel', hidden: 'until-found' }})
);

global.document = {{
  readyState: 'complete',
  getElementById(id) {{ return byId[id] || null; }},
  querySelectorAll(sel) {{
    if (sel === '[role="tab"]') return tabs;
    if (sel === '[role="tabpanel"]') return panels;
    return [];
  }},
  createElementNS(_ns, tag) {{ return makeNode(tag); }},
  addEventListener() {{}}
}};

require({json.dumps(str(js_path))});

const BAD_TOK = /\\b(NaN|undefined|Infinity)\\b/;
function collectSvgTexts(node, out) {{
  if (!node) return;
  if (node.tagName === 'text' && !node._attrs.transform) out.push(node);
  for (const ch of (node.children || [])) collectSvgTexts(ch, out);
}}

function auditSvg(svgNode, label) {{
  const vbAttr = svgNode.getAttribute('viewBox');
  if (!vbAttr) throw new Error('Missing viewBox on ' + label);
  const [vx, vy, vw, vh] = vbAttr.split(' ').map(Number);
  const texts = [];
  collectSvgTexts(svgNode, texts);
  if (!texts.length) throw new Error('No SVG text elements in ' + label);
  const boxes = texts.map(t => {{
    if (BAD_TOK.test(t.textContent)) throw new Error('SVG BAD TOKEN ' + label + ': ' + t.textContent);
    const fs = parseFloat(t._attrs['font-size'] || '10');
    const w = t.textContent.length * fs * 0.62;
    const h = fs * 1.05;
    const x = parseFloat(t._attrs.x);
    const y = parseFloat(t._attrs.y);
    if (!Number.isFinite(x) || !Number.isFinite(y)) throw new Error('SVG NON-FINITE COORD ' + label + ': ' + t.textContent);
    const anchor = t._attrs['text-anchor'] || 'start';
    const x0 = anchor === 'middle' ? x - w / 2 : (anchor === 'end' ? x - w : x);
    return {{ text: t.textContent, x0, x1: x0 + w, y0: y - h * 0.85, y1: y + h * 0.15 }};
  }});
  for (const b of boxes) {{
    if (b.x0 < vx - 1 || b.x1 > vx + vw + 1 || b.y0 < vy - 1 || b.y1 > vy + vh + 1) {{
      throw new Error('SVG CLIP ' + label + ': ' + b.text);
    }}
  }}
  for (let i = 0; i < boxes.length; i++) {{
    for (let j = i + 1; j < boxes.length; j++) {{
      const a = boxes[i], b = boxes[j];
      if (Math.min(a.x1, b.x1) > Math.max(a.x0, b.x0) && Math.min(a.y1, b.y1) > Math.max(a.y0, b.y0)) {{
        throw new Error('SVG OVERLAP ' + label + ': ' + a.text + ' <-> ' + b.text);
      }}
    }}
  }}
}}

// Tabs click + keyboard navigation + beforematch
tabs[3].dispatch('click');
if (tabs[3].getAttribute('aria-selected') !== 'true' || panels[3].hasAttribute('hidden')) {{
  throw new Error('tab-v4 activation failed');
}}
tabs[3].dispatch('keydown', {{ key: 'ArrowRight', preventDefault() {{}} }});
if (tabs[4].getAttribute('aria-selected') !== 'true' || panels[4].hasAttribute('hidden')) {{
  throw new Error('tab ArrowRight failed');
}}
tabs[4].dispatch('keydown', {{ key: 'Home', preventDefault() {{}} }});
if (tabs[0].getAttribute('aria-selected') !== 'true') throw new Error('tab Home failed');
tabs[0].dispatch('keydown', {{ key: 'End', preventDefault() {{}} }});
if (tabs[5].getAttribute('aria-selected') !== 'true') throw new Error('tab End failed');
panels[2].dispatch('beforematch');
if (tabs[2].getAttribute('aria-selected') !== 'true' || panels[2].hasAttribute('hidden')) {{
  throw new Error('beforematch activation failed');
}}

// Visual 1: filters (dispatching directly on BOTH selects), pairwise province rect disjointness, empty-state + Reset
for (const [grp, bn, expectCount, fireBn] of [
  ['all', 'all', 17, false],
  ['Structure', 'all', 4, false],
  ['Envelope', 'all', 4, false],
  ['Utilities', 'all', 4, false],
  ['Interiors', 'all', 3, false],
  ['Sealants & Coatings', 'all', 2, false],
  ['all', '1', 2, true],
  ['Sealants & Coatings', '1', 0, true]
]) {{
  byId['v1-group-filter'].value = grp;
  byId['v1-bottleneck-filter'].value = bn;
  byId[fireBn ? 'v1-bottleneck-filter' : 'v1-group-filter'].dispatch('change');
  const shown = v1Rows.filter(r => r.style.display !== 'none').length;
  if (shown !== expectCount) throw new Error('V1 filter mismatch: ' + grp + '/' + bn + ' got ' + shown);
  if (BAD_TOK.test(byId['v1-readout'].textContent)) throw new Error('V1 readout bad token: ' + byId['v1-readout'].textContent);
  auditSvg(byId['v1-map-svg'], 'v1-' + grp + '-' + bn);
  if (expectCount === 0 && byId['v1-empty-row'].hidden) throw new Error('V1 empty-row should show when 0 rows match');
}}
// Verify pairwise province <rect> disjointness (>= 8 px gap) directly in rendered V1 SVG
const provRects = byId['v1-map-svg'].children.filter(c => c.tagName === 'rect' && c._attrs.rx === '6');
if (provRects.length !== 9) throw new Error('Expected 9 province rects in V1 SVG, got ' + provRects.length);
for (let i = 0; i < provRects.length; i++) {{
  const a = provRects[i]._attrs;
  const ax0 = parseFloat(a.x), ay0 = parseFloat(a.y), ax1 = ax0 + parseFloat(a.width), ay1 = ay0 + parseFloat(a.height);
  for (let j = i + 1; j < provRects.length; j++) {{
    const b = provRects[j]._attrs;
    const bx0 = parseFloat(b.x), by0 = parseFloat(b.y), bx1 = bx0 + parseFloat(b.width), by1 = by0 + parseFloat(b.height);
    const gap = Math.max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1);
    if (gap < 8) throw new Error('V1 SVG province rects too close/overlapping: gap=' + gap);
  }}
}}
byId['v1-reset-filters'].dispatch('click');
if (v1Rows.filter(r => r.style.display !== 'none').length !== 17) throw new Error('V1 reset button did not restore 17 rows');

// Visual 2: dispatch on ALL three controls (scale, binder, truck) + SUP-C01 check + SVG audit
for (const sid of ['V0', 'V1', 'V2', '10K_YR', '100K_YR']) {{
  byId['v2-scale-select'].value = sid;
  byId['v2-scale-select'].selectedIndex = byId['v2-scale-select'].options.findIndex(o => o.value === sid);
  byId['v2-scale-select'].dispatch('change');
  for (const bid of ['OPC', 'OPC_SLAG', 'LC3', 'GEOPOLYMER']) {{
    byId['v2-binder-select'].value = bid;
    byId['v2-binder-select'].selectedIndex = byId['v2-binder-select'].options.findIndex(o => o.value === bid);
    byId['v2-binder-select'].dispatch('change');
    for (const cap of ['25', '20']) {{
      byId['v2-truck-select'].value = cap;
      byId['v2-truck-select'].dispatch('change');
      if (BAD_TOK.test(byId['v2-readout'].textContent)) throw new Error('V2 readout bad token');
      auditSvg(byId['v2-flow-svg'], 'v2-' + sid + '-' + bid + '-' + cap);
    }}
  }}
}}
if (!byId['v2-flow-svg'].children.some(c => c.tagName === 'text' && (c.textContent.includes('+64%') || c.textContent.includes('+62%') || c.textContent.includes('SUP-C01')))) {{
  throw new Error('V2 SVG missing SUP-C01 callout');
}}

// Visual 3: layer controls + verify pillars render only on all/build, not power, and v3-readout updates
for (const layer of ['all', 'build', 'power']) {{
  byId['v3-layer-select'].value = layer;
  byId['v3-layer-select'].dispatch('change');
  auditSvg(byId['v3-site-svg'], 'v3-' + layer);
  if (!byId['v3-readout'].textContent || BAD_TOK.test(byId['v3-readout'].textContent)) {{
    throw new Error('V3 readout missing or bad token for ' + layer + ': ' + byId['v3-readout'].textContent);
  }}
  const circles = byId['v3-site-svg'].children.filter(c => c.tagName === 'circle').length;
  if ((layer === 'all' || layer === 'build') && circles !== 8) throw new Error('V3 expected 8 pillars for ' + layer + ', got ' + circles);
  if (layer === 'power' && circles !== 0) throw new Error('V3 should hide pillars on power layer, got ' + circles);
}}

// Visual 4: dispatch on BOTH tier and stage selects + empty-state + Reset
for (const [tier, stage, expectCount, fireStage] of [
  ['all', 'all', 49, false],
  ['Tier A', 'all', 11, false],
  ['Tier B', 'all', 17, false],
  ['Tier C', 'all', 11, false],
  ['P-1 Rig', 'all', 10, false],
  ['all', 'P-1', 10, true],
  ['P-1 Rig', 'S1', 0, true]
]) {{
  byId['v4-tier-filter'].value = tier;
  byId['v4-stage-filter'].value = stage;
  byId[fireStage ? 'v4-stage-filter' : 'v4-tier-filter'].dispatch('change');
  const shown = v4Rows.filter(r => r.style.display !== 'none').length;
  if (shown !== expectCount) throw new Error('V4 filter mismatch: ' + tier + '/' + stage + ' got ' + shown);
  if (!byId['v4-count'].textContent.includes('Showing ' + expectCount + ' of 49')) {{
    throw new Error('V4 count text mismatch: ' + byId['v4-count'].textContent);
  }}
  if (BAD_TOK.test(byId['v4-count'].textContent)) throw new Error('V4 count bad token');
  if (expectCount === 0 && byId['v4-empty-row'].hidden) throw new Error('V4 empty-row should show when 0 rows match');
}}
byId['v4-reset-filters'].dispatch('click');
if (v4Rows.filter(r => r.style.display !== 'none').length !== 49) throw new Error('V4 reset did not restore 49 rows');

// Visual 5: target selector + SVG audit + [CAT]/[TGT] + part_ids readout + tool/part table filtering
for (const tgt of ['all', 'ACMS-PRINTER-01', 'ACMS-CRAWLER-M2', 'P1-RIGS-T1-T10']) {{
  byId['v5-target-select'].value = tgt;
  byId['v5-target-select'].dispatch('change');
  auditSvg(byId['v5-graph-svg'], 'v5-' + tgt);
  if (BAD_TOK.test(byId['v5-readout'].textContent)) throw new Error('V5 readout bad token');
}}
if (!byId['v5-readout'].textContent.includes('P1-RIGS-T1-T10') || !byId['v5-readout'].textContent.includes('PART-')) {{
  throw new Error('V5 readout missing target or part_ids: ' + byId['v5-readout'].textContent);
}}
const v5Texts = byId['v5-graph-svg'].children.filter(c => c.tagName === 'text').map(c => c.textContent);
if (!v5Texts.some(t => t.includes('[CAT]')) || !v5Texts.some(t => t.includes('[TGT]'))) {{
  throw new Error('V5 SVG missing non-color [CAT]/[TGT] markers');
}}
const shownV5Parts = v5PartRows.filter(r => r.style.display !== 'none').length;
if (shownV5Parts === 0 || shownV5Parts >= 26) {{
  throw new Error('V5 selecting P1-RIGS-T1-T10 should filter parts table rows, got ' + shownV5Parts);
}}

// Visual 6: scope filter + SVG audit + CLASH/OK badges + table row filtering + readout
const v6Counts = {{}};
for (const scope of ['all', 'indoor', 'clash']) {{
  byId['v6-scope-filter'].value = scope;
  byId['v6-scope-filter'].dispatch('change');
  auditSvg(byId['v6-env-svg'], 'v6-' + scope);
  if (BAD_TOK.test(byId['v6-readout'].textContent)) throw new Error('V6 readout bad token');
  v6Counts[scope] = v6EnvRows.filter(r => r.style.display !== 'none').length;
}}
if (!(v6Counts.all > v6Counts.indoor && v6Counts.indoor > 0 && v6Counts.clash > 0)) {{
  throw new Error('V6 table row filtering mismatch: ' + JSON.stringify(v6Counts));
}}
const v6Texts = byId['v6-env-svg'].children.filter(c => c.tagName === 'text').map(c => c.textContent);
if (!v6Texts.some(t => t === 'CLASH')) throw new Error('V6 clash scope missing CLASH badge');

console.log('NODE_SUPPLY_DOM_HARNESS_OK');
"""
            harness_path.write_text(harness_js, encoding="utf-8")
            proc = subprocess.run([node, str(harness_path)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("NODE_SUPPLY_DOM_HARNESS_OK", proc.stdout)

    def test_cli_exit_codes_check_missing_drifted_and_path_guards(self) -> None:
        env = self._cli_env()
        oce_cmd = [sys.executable, "-m", "open_construction_equipment", "acms-supply"]
        mod_cmd = [sys.executable, "-m", "open_construction_equipment.acms_supply_equipment"]

        # 1. Checked-in --check and --json return 0 via primary `oce acms-supply` CLI & module entrypoint
        for cmd in (oce_cmd, mod_cmd):
            ok_proc = subprocess.run([*cmd, "--check"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)
        json_proc = subprocess.run([*oce_cmd, "--json"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(json_proc.returncode, 0, json_proc.stderr)
        cli_payload = json.loads(json_proc.stdout)
        self.assertEqual(cli_payload["verdict"], "DOES NOT SERVE")
        self.assertEqual(cli_payload["gates_unsigned"], 12)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            scoped = tmp_dir / "scoped_root"
            _copy_scoped_supply_root(scoped)

            # 2. Missing docs/acms-supply-equipment.html -> exit 1 without creating file
            miss_proc = subprocess.run(
                [*oce_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(miss_proc.returncode, 1, miss_proc.stderr)
            self.assertFalse((scoped / "docs/acms-supply-equipment.html").exists())
            self.assertNotIn("Traceback", miss_proc.stderr)

            # 3. Drifted docs/acms-supply-equipment.html -> exit 1 without mutating file
            target = scoped / "docs/acms-supply-equipment.html"
            target.write_text("drifted\n", encoding="utf-8")
            drift_proc = subprocess.run(
                [*oce_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(drift_proc.returncode, 1, drift_proc.stderr)
            self.assertEqual(target.read_text(encoding="utf-8"), "drifted\n")
            self.assertNotIn("Traceback", drift_proc.stderr)

            # 4. --out writes valid deterministic pure-ASCII HTML with fixed docs/-relative links
            out_file = tmp_dir / "nested/supply.html"
            write_proc = subprocess.run(
                [*oce_cmd, "--root", str(scoped), "--out", str(out_file)],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(write_proc.returncode, 0, write_proc.stderr)
            self.assertTrue(out_file.is_file())
            written = out_file.read_text(encoding="utf-8")
            self.assertTrue(written.isascii())
            self.assertNotIn('href="../', written)

            # 5. --check --out, symlink, symlink ancestor, dir, FIFO, and bad --root -> exit 2
            real_target = tmp_dir / "real.html"
            real_target.write_text("preserve\n", encoding="utf-8")
            sym_out = tmp_dir / "sym.html"
            sym_out.symlink_to(real_target)

            real_dir = tmp_dir / "real_dir"
            real_dir.mkdir()
            sym_dir = tmp_dir / "sym_dir"
            sym_dir.symlink_to(real_dir)

            bad_dir = tmp_dir / "not_a_file_dir"
            bad_dir.mkdir()

            bad_cases = [
                ["--root", str(scoped), "--check", "--out", str(out_file)],
                ["--root", str(scoped), "--out", str(sym_out)],
                ["--root", str(scoped), "--out", str(sym_dir / "out.html")],
                ["--root", str(scoped), "--out", str(bad_dir)],
                ["--root", str(bad_dir)],
            ]
            if hasattr(os, "mkfifo"):
                fifo_out = tmp_dir / "out.fifo"
                os.mkfifo(fifo_out)
                bad_cases.append(["--root", str(scoped), "--out", str(fifo_out)])

            for args in bad_cases:
                bad_proc = subprocess.run(
                    [*oce_cmd, *args],
                    cwd=tmp_dir,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(bad_proc.returncode, 2, f"{args}: {bad_proc.stderr}")
                self.assertNotIn("Traceback", bad_proc.stderr)
            self.assertEqual(real_target.read_text(encoding="utf-8"), "preserve\n")

    def test_cli_relative_out_from_external_cwd_writes_relative_to_cwd(self) -> None:
        env = self._cli_env()
        with tempfile.TemporaryDirectory() as tmp:
            ext_cwd = Path(tmp) / "external_cwd"
            ext_cwd.mkdir()
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "open_construction_equipment",
                    "acms-supply",
                    "--out",
                    "rel_test.html",
                ],
                cwd=ext_cwd,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rel_out = ext_cwd / "rel_test.html"
            self.assertTrue(rel_out.is_file())
            self.assertFalse((ROOT / "rel_test.html").exists())
            content = rel_out.read_text(encoding="utf-8")
            self.assertTrue(content.isascii())
            self.assertIn("ACMS-01 Supply", content)

    def test_standalone_module_main_flag_ordering_and_symlink_root(self) -> None:
        env = self._cli_env()
        mod_cmd = [sys.executable, "-m", "open_construction_equipment.acms_supply_equipment"]
        oce_cmd = [sys.executable, "-m", "open_construction_equipment", "acms-supply"]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            scoped = tmp_dir / "scoped_root"
            _copy_scoped_supply_root(scoped)

            # 1. Drifted --check --json must exit 1 with EMPTY stdout (no premature JSON dump)
            drifted = tmp_dir / "drifted.html"
            drifted.write_text("<html>stale</html>\n", encoding="ascii")
            drift_proc = subprocess.run(
                [*mod_cmd, "--root", str(scoped), "--check", "--json", "--out", str(drifted)],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(drift_proc.returncode, 1, drift_proc.stderr)
            self.assertEqual(drift_proc.stdout, "")

            # 2. --write-html --check on a new file writes first and verifies byte-identical (exit 0)
            fresh = tmp_dir / "fresh.html"
            wc_proc = subprocess.run(
                [*mod_cmd, "--root", str(scoped), "--write-html", "--check", "--out", str(fresh)],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(wc_proc.returncode, 0, wc_proc.stderr)
            self.assertTrue(fresh.is_file())

            # 3. --json --out writes HTML AND emits canonical JSON
            json_out = tmp_dir / "json_out.html"
            jo_proc = subprocess.run(
                [*mod_cmd, "--root", str(scoped), "--json", "--out", str(json_out)],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(jo_proc.returncode, 0, jo_proc.stderr)
            self.assertTrue(json_out.is_file())
            self.assertEqual(json.loads(jo_proc.stdout)["verdict"], "DOES NOT SERVE")

            # 4. Discriminating root=target_root forwarding check under symlinked mount prefix
            from open_construction_equipment import acms_io, cli as oce_cli

            sym_parent = tmp_dir / "sym_mount"
            sym_parent.symlink_to(scoped)
            # Without explicit root=sym_parent, atomic_write_bytes rejects the symlinked parent.
            with self.assertRaises(OSError):
                acms_io.atomic_write_bytes(sym_parent / "docs/out.html", b"ok\n", root=None)
            # With explicit root=sym_parent, atomic_write_bytes anchors at sym_parent and succeeds.
            written = acms_io.atomic_write_bytes(sym_parent / "docs/out.html", b"ok\n", root=sym_parent)
            self.assertEqual(written.read_bytes(), b"ok\n")
            # _run_acms_studio_html_cli must forward root=target_root so a symlinked target_root succeeds.
            rc_cli, _, written_cli = oce_cli._run_acms_studio_html_cli(
                target_root=sym_parent,
                default_rel="docs/out_cli.html",
                out_arg=None,
                check_mode=False,
                json_mode=False,
                label="acms-supply-test",
                build_bundle=lambda: {"ok": True},
                render_html=lambda _b, _p: "<html>ok</html>\n",
                serialize_json=lambda _b: "{}\n",
            )
            self.assertEqual(rc_cli, 0)
            self.assertIsNotNone(written_cli)
            self.assertEqual((scoped / "docs/out_cli.html").read_bytes(), b"<html>ok</html>\n")

            sym_proc = subprocess.run(
                [*oce_cmd, "--root", str(sym_parent)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(sym_proc.returncode, 0, sym_proc.stderr)
            self.assertTrue((scoped / "docs/acms-supply-equipment.html").is_file())

    def test_supply_studio_contrast_print_and_v3_readout_hygiene(self) -> None:
        html = (ROOT / sup.SUPPLY_HTML_REL).read_text(encoding="ascii")
        self.assertNotIn("#7a7f76", html)
        self.assertNotIn("#8a8f85", html)
        self.assertIn('id="v3-readout"', html)
        self.assertIn("3m Excl Ring | 2.4m Fence", html)
        self.assertIn(".table-wrapper { overflow: visible; }", html)
        self.assertIn('id="v5-hw-tbody"', html)
        self.assertIn('id="v5-hw-empty-row"', html)
        self.assertIn('data-targets="ACMS-PRINTER-01"', html)
        self.assertIn("DI-APR-DEFLECTION-EXCEEDED", html)
        self.assertIn("DI-ABT-BINGHAM-HOSE-EXCEEDED", html)
        self.assertIn("ENG-C02", html)
        self.assertNotIn("No gallery clash (R0 unreviewed)", html)
        self.assertNotIn("pill-ok\">None surfaced", html)
        self.assertNotIn("Committed 12-file Tier A", html)
        bundle = sup.build_supply_equipment_bundle(ROOT)
        self.assertEqual(len(bundle["visual_5_bootstrap_graph"]["tier_a_hardware_packages"]), 5)


if __name__ == "__main__":
    unittest.main()

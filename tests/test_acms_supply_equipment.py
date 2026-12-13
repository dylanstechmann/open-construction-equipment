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
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from open_construction_equipment import acms_supply_equipment as sup  # noqa: E402
from open_construction_equipment.validation import _false_owner_attribution  # noqa: E402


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
        for mat in materials:
            self.assertIn(mat["province_id"], provinces_by_id)
            self.assertIn(mat["id"], provinces_by_id[mat["province_id"]]["primary_materials"])
            self.assertTrue(mat["us_output"])
            self.assertTrue(mat["import_reliance"])
            self.assertTrue(mat["energy_gj_t"])
            self.assertIn(mat["automation_1_5"], (1, 2, 3, 4, 5))
            self.assertIn(mat["bottleneck_rank"], (1, 2, 3, 4, 5))
            self.assertTrue(mat["epistemic_label"])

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

        # Binder clinker & CO2 scaling
        self.assertGreater(row_10k_opc["clinker_t_day"], row_10k_lc3["clinker_t_day"])
        self.assertGreater(row_10k_lc3["clinker_t_day"], row_10k_geo["clinker_t_day"])
        self.assertGreater(row_10k_opc["binder_co2_t_day"], row_10k_lc3["binder_co2_t_day"])

        # SUP-C01..C03 contradictions
        sup_c = {c["id"]: c for c in v2["contradictions"]}
        self.assertEqual(list(sup_c.keys()), ["SUP-C01", "SUP-C02", "SUP-C03"])
        self.assertIn("+62%", sup_c["SUP-C01"]["delta_summary"])
        self.assertIn("340 -> 550/day", sup_c["SUP-C01"]["delta_summary"])
        self.assertIn("1.1 vs. 0.9", sup_c["SUP-C02"]["title"])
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
        self.assertGreater(v5["total_shop_footprint_m2"], 0.0)
        self.assertGreater(v5["total_shop_power_kw"], 0.0)
        self.assertIs(v5["safety_py_present"], True)
        self.assertIs(v5["command_gate_hpp_present"], True)
        self.assertEqual(len(v5["tools"]), 17)
        self.assertEqual(len(v5["shared_parts"]), 26)
        self.assertTrue(all(t["bootstrapped_targets"] for t in v5["tools"]))
        self.assertTrue(all(p["bootstrapped_targets"] for p in v5["shared_parts"]))
        for acms_id in (
            "ACMS-PRINTER-01",
            "ACMS-BATCHER-01",
            "ACMS-CARRIER-01",
            "ACMS-CRAWLER-M2",
            "ACMS-RAIL-ARM-01",
        ):
            self.assertIn(acms_id, v5["live_equipment_ids"])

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
        self.assertIn("0/12 ACMS gates <strong>unsigned</strong>", html_text)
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
        mutated["visual_2_pit_to_site"]["contradictions"][0]["title"] = adversarial  # type: ignore[index]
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
        self.assertEqual(json.loads(raw_json)["visual_2_pit_to_site"]["contradictions"][0]["title"], adversarial)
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
            harness_path = Path(tmp) / "harness.js"
            js_path.write_text(m_js.group(1), encoding="utf-8")
            bundle_path.write_text(m_json.group(1), encoding="utf-8")

            check_proc = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True)
            self.assertEqual(check_proc.returncode, 0, check_proc.stderr)

            harness_js = f"""
const fs = require('fs');
const bundleText = fs.readFileSync({json.dumps(str(bundle_path))}, 'utf8');
const bundleObj = JSON.parse(bundleText);

function makeNode(tag, id, initAttrs) {{
  const listeners = {{}};
  const attrs = Object.assign({{}}, initAttrs || {{}});
  return {{
    tagName: tag,
    id: id || '',
    value: '',
    options: [],
    selectedIndex: 0,
    textContent: id === 'acms-supply-bundle' ? bundleText : '',
    children: [],
    style: {{}},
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
      if (this.id === 'v1-mat-tbody' && sel === 'tr') return v1Rows;
      if (this.id === 'v4-matrix-tbody' && sel === 'tr') return v4Rows;
      return [];
    }},
    focus() {{}}
  }};
}}

const byId = {{}};
function ensure(tag, id, val, opts) {{
  const n = makeNode(tag, id);
  if (val !== undefined) n.value = val;
  if (opts) {{
    n.options = opts.map(o => ({{ value: o.id || o.value, text: o.label || o.text }}));
    n.selectedIndex = Math.max(0, opts.findIndex(o => (o.id || o.value) === n.value));
  }}
  byId[id] = n;
  return n;
}}

ensure('script', 'acms-supply-bundle');
ensure('select', 'v1-group-filter', 'all');
ensure('select', 'v1-bottleneck-filter', 'all');
ensure('svg', 'v1-map-svg');
ensure('p', 'v1-readout');
ensure('tbody', 'v1-mat-tbody');

ensure('select', 'v2-scale-select', '10K_YR', bundleObj.visual_2_pit_to_site.scales);
ensure('select', 'v2-binder-select', 'LC3', bundleObj.visual_2_pit_to_site.binders);
ensure('select', 'v2-truck-select', '20', [{{ value: '25', text: '25 t' }}, {{ value: '20', text: '20 t' }}]);
ensure('svg', 'v2-flow-svg');
ensure('p', 'v2-readout');

ensure('select', 'v3-layer-select', 'all');
ensure('svg', 'v3-site-svg');

ensure('select', 'v4-tier-filter', 'all');
ensure('select', 'v4-stage-filter', 'all');
ensure('tbody', 'v4-matrix-tbody');
ensure('p', 'v4-count');

ensure('select', 'v5-target-select', 'all');
ensure('svg', 'v5-graph-svg');
ensure('p', 'v5-readout');

ensure('select', 'v6-scope-filter', 'all');
ensure('svg', 'v6-env-svg');

const v1Rows = bundleObj.visual_1_materials_usgs.materials.map(m =>
  makeNode('tr', '', {{ 'data-group': m.group, 'data-bn': String(m.bottleneck_rank) }})
);
const v4Rows = bundleObj.visual_4_equipment_matrix.rows.map(r =>
  makeNode('tr', '', {{ 'data-tier': r.tier, 'data-stage': r.stage }})
);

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
    const fs = parseFloat(t._attrs['font-size'] || '10');
    const w = t.textContent.length * fs * 0.62;
    const h = fs * 1.05;
    const x = parseFloat(t._attrs.x);
    const y = parseFloat(t._attrs.y);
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

// Tabs click + keyboard navigation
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

// Visual 1: filters + SVG audit
for (const [grp, bn, expectCount] of [
  ['all', 'all', 17],
  ['Structure', 'all', 4],
  ['Envelope', 'all', 4],
  ['Utilities', 'all', 4],
  ['Interiors', 'all', 3],
  ['Sealants & Coatings', 'all', 2],
  ['all', '1', 2]
]) {{
  byId['v1-group-filter'].value = grp;
  byId['v1-bottleneck-filter'].value = bn;
  byId['v1-group-filter'].dispatch('change');
  const shown = v1Rows.filter(r => r.style.display !== 'none').length;
  if (shown !== expectCount) throw new Error('V1 filter mismatch: ' + grp + '/' + bn + ' got ' + shown);
  auditSvg(byId['v1-map-svg'], 'v1-' + grp + '-' + bn);
}}

// Visual 2: scale/binder/truck controls + SUP-C01 +62% + SVG audit
for (const sid of ['V0', 'V1', 'V2', '10K_YR', '100K_YR']) {{
  byId['v2-scale-select'].value = sid;
  byId['v2-scale-select'].selectedIndex = byId['v2-scale-select'].options.findIndex(o => o.value === sid);
  for (const bid of ['OPC', 'OPC_SLAG', 'LC3', 'GEOPOLYMER']) {{
    byId['v2-binder-select'].value = bid;
    byId['v2-binder-select'].selectedIndex = byId['v2-binder-select'].options.findIndex(o => o.value === bid);
    for (const cap of ['25', '20']) {{
      byId['v2-truck-select'].value = cap;
      byId['v2-truck-select'].dispatch('change');
      auditSvg(byId['v2-flow-svg'], 'v2-' + sid + '-' + bid + '-' + cap);
    }}
  }}
}}
if (!byId['v2-flow-svg'].children.some(c => c.tagName === 'text' && c.textContent.includes('+64%') || c.textContent.includes('+62%') || c.textContent.includes('SUP-C01'))) {{
  throw new Error('V2 SVG missing SUP-C01 callout');
}}

// Visual 3: layer controls + SVG audit
for (const layer of ['all', 'build', 'power']) {{
  byId['v3-layer-select'].value = layer;
  byId['v3-layer-select'].dispatch('change');
  auditSvg(byId['v3-site-svg'], 'v3-' + layer);
}}

// Visual 4: tier + stage filters (11 Tier A + 17 Tier B + 11 Tier C + 10 P-1 Rigs = 49)
for (const [tier, stage, expectCount] of [
  ['all', 'all', 49],
  ['Tier A', 'all', 11],
  ['Tier B', 'all', 17],
  ['Tier C', 'all', 11],
  ['P-1 Rig', 'all', 10],
  ['all', 'P-1', 10]
]) {{
  byId['v4-tier-filter'].value = tier;
  byId['v4-stage-filter'].value = stage;
  byId['v4-tier-filter'].dispatch('change');
  const shown = v4Rows.filter(r => r.style.display !== 'none').length;
  if (shown !== expectCount) throw new Error('V4 filter mismatch: ' + tier + '/' + stage + ' got ' + shown);
  if (!byId['v4-count'].textContent.includes('Showing ' + expectCount + ' of 49')) {{
    throw new Error('V4 count text mismatch: ' + byId['v4-count'].textContent);
  }}
}}

// Visual 5: target selector + SVG audit
for (const tgt of ['all', 'ACMS-PRINTER-01', 'ACMS-CRAWLER-M2', 'P1-RIGS-T1-T10']) {{
  byId['v5-target-select'].value = tgt;
  byId['v5-target-select'].dispatch('change');
  auditSvg(byId['v5-graph-svg'], 'v5-' + tgt);
}}
if (!byId['v5-readout'].textContent.includes('P1-RIGS-T1-T10')) {{
  throw new Error('V5 readout did not update for P1-RIGS-T1-T10');
}}

// Visual 6: scope filter + SVG audit
for (const scope of ['all', 'indoor', 'clash']) {{
  byId['v6-scope-filter'].value = scope;
  byId['v6-scope-filter'].dispatch('change');
  auditSvg(byId['v6-env-svg'], 'v6-' + scope);
}}

console.log('NODE_SUPPLY_DOM_HARNESS_OK');
"""
            harness_path.write_text(harness_js, encoding="utf-8")
            proc = subprocess.run([node, str(harness_path)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("NODE_SUPPLY_DOM_HARNESS_OK", proc.stdout)

    def test_cli_exit_codes_check_missing_drifted_and_path_guards(self) -> None:
        env = self._cli_env()
        base_cmd = [sys.executable, "-m", "open_construction_equipment.acms_supply_equipment"]

        # 1. Checked-in --check returns 0
        ok_proc = subprocess.run([*base_cmd, "--check"], cwd=ROOT, env=env, capture_output=True, text=True)
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            scoped = tmp_dir / "scoped_root"
            _copy_scoped_supply_root(scoped)

            # 2. Missing docs/acms-supply-equipment.html -> exit 1 without creating file
            miss_proc = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(miss_proc.returncode, 1, miss_proc.stderr)
            self.assertFalse((scoped / "docs/acms-supply-equipment.html").exists())
            self.assertNotIn("Traceback", miss_proc.stderr)

            # 3. Drifted docs/acms-supply-equipment.html -> exit 1 without mutating file
            target = scoped / "docs/acms-supply-equipment.html"
            target.write_text("drifted\n", encoding="utf-8")
            drift_proc = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--check"],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(drift_proc.returncode, 1, drift_proc.stderr)
            self.assertEqual(target.read_text(encoding="utf-8"), "drifted\n")
            self.assertNotIn("Traceback", drift_proc.stderr)

            # 4. --out writes valid deterministic pure-ASCII HTML
            out_file = tmp_dir / "nested/supply.html"
            write_proc = subprocess.run(
                [*base_cmd, "--root", str(scoped), "--out", str(out_file)],
                cwd=tmp_dir,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(write_proc.returncode, 0, write_proc.stderr)
            self.assertTrue(out_file.is_file())
            self.assertTrue(out_file.read_text(encoding="utf-8").isascii())

            # 5. Symlink output, symlink ancestor, directory output, root-escape relative --out, and bad --root -> exit 2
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

            for args in (
                ["--root", str(scoped), "--out", str(sym_out)],
                ["--root", str(scoped), "--out", str(sym_dir / "out.html")],
                ["--root", str(scoped), "--out", str(bad_dir)],
                ["--root", str(scoped), "--out", "../escape.html"],
                ["--root", str(bad_dir)],
            ):
                bad_proc = subprocess.run(
                    [*base_cmd, *args],
                    cwd=tmp_dir,
                    env=env,
                    capture_output=True,
                    text=True,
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


if __name__ == "__main__":
    unittest.main()

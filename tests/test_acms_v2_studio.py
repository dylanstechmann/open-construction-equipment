# SPDX-License-Identifier: Apache-2.0
"""CLI, offline HTML studio, CSP, pure-ASCII, and JS syntax tests for ACMS-V2."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.acms_v2_studio import (
    ACMS_V2_HTML_REL,
    ACMS_V2_SUITE_SCHEMA,
    build_acms_v2_suite_bundle,
    render_acms_v2_studio_html,
)
from open_construction_equipment.validation import repository_root

ROOT = repository_root()


class AcmsV2StudioAndCliTests(unittest.TestCase):
    def test_committed_studio_html_matches_generator_csp_ascii_and_node(self) -> None:
        committed_path = ROOT / ACMS_V2_HTML_REL
        self.assertTrue(committed_path.is_file())
        committed_bytes = committed_path.read_bytes()
        bundle = build_acms_v2_suite_bundle()
        rendered = render_acms_v2_studio_html(bundle, committed_path)
        self.assertTrue(rendered.isascii())
        self.assertEqual(committed_bytes, rendered.encode("ascii"))
        self.assertNotIn("style=", rendered)
        self.assertNotIn("../", rendered)
        urls = re.findall(r"https?://[^\s'\"<>]+", rendered)
        self.assertEqual(urls, ["http://www.w3.org/2000/svg"])
        self.assertIn("Content-Security-Policy", rendered)
        self.assertRegex(rendered, r"script-src 'sha256-[A-Za-z0-9+/=]+'")
        self.assertRegex(rendered, r"style-src 'sha256-[A-Za-z0-9+/=]+'")
        self.assertNotIn("&#x27;", rendered)
        self.assertIn("<noscript>", rendered)
        self.assertIn('<main id="main-content">', rendered)
        self.assertIn('scope="col"', rendered)
        self.assertIn('aria-controls="tab-compiler"', rendered)
        self.assertIn('aria-labelledby="btn-tab-compiler"', rendered)
        self.assertIn('aria-controls="tab-rigs"', rendered)
        self.assertIn('aria-labelledby="btn-tab-rigs"', rendered)
        self.assertIn('aria-controls="tab-cells"', rendered)
        self.assertIn('aria-labelledby="btn-tab-cells"', rendered)
        self.assertIn('aria-controls="tab-fleet"', rendered)
        self.assertIn('aria-labelledby="btn-tab-fleet"', rendered)
        self.assertIn('id="acms-v2-rigs"', rendered)
        self.assertIn('id="rig0-site-svg"', rendered)
        self.assertIn('id="rig2b-wedge-svg"', rendered)
        self.assertIn('id="rig1-wear-svg"', rendered)
        self.assertIn('id="rig3-truss-svg"', rendered)
        self.assertIn('id="rig4-spine-svg"', rendered)
        self.assertIn('id="rig5-room-svg"', rendered)
        self.assertIn('id="cells-hub-svg"', rendered)
        self.assertIn('id="fleet-ramp-svg"', rendered)
        self.assertIn('id="r0-slope-slider"', rendered)
        self.assertIn('id="r0-torque-slider"', rendered)
        self.assertIn('id="r2-angle-slider"', rendered)
        self.assertIn('id="r1-cycle-slider"', rendered)
        self.assertIn('id="r3-span-slider"', rendered)
        self.assertIn('id="r4-mass-slider"', rendered)
        self.assertIn('id="r4-height-slider"', rendered)
        self.assertIn('id="r5-drift-slider"', rendered)
        self.assertIn('id="fc-mwp-slider"', rendered)
        self.assertIn('id="fb-alloc-slider"', rendered)
        self.assertIn('id="fb-mansions-slider"', rendered)
        self.assertIn(".var-btn, .fc-var-btn, .r0-site-btn, .fb-mode-btn", rendered)
        self.assertIn('.fc-var-btn[aria-pressed="true"]', rendered)
        self.assertIn('.r0-site-btn[aria-pressed="true"]', rendered)
        self.assertIn('.fb-mode-btn[aria-pressed="true"]', rendered)
        self.assertIn('aria-live="polite"', rendered)
        self.assertIn("CLIENT_PREVIEW_UNREVIEWED", rendered)
        self.assertIn("134.33 MWh", rendered)

        if shutil.which("node") is not None:
            scripts = re.findall(r"<script>(.*?)</script>", rendered, re.S)
            self.assertEqual(len(scripts), 1)
            data_m = re.search(r'<script id="acms-v2-data" type="application/json">(.*?)</script>', rendered, re.S)
            rigs_m = re.search(r'<script id="acms-v2-rigs" type="application/json">(.*?)</script>', rendered, re.S)
            self.assertIsNotNone(data_m)
            self.assertIsNotNone(rigs_m)
            sliders = dict(re.findall(r'id="([^"]*-slider)"[^>]*value="([^"]+)"', rendered))
            with tempfile.TemporaryDirectory(prefix="oce-v2-js-") as tmp:
                js_file = Path(tmp) / "studio.js"
                js_file.write_text(scripts[0], encoding="ascii")
                proc = subprocess.run(["node", "--check", str(js_file)], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                # Verify default Rig 0/3/4/5, ALL 5 Feedstock Cells variants, ALL 6 Rig 0 archetypes,
                # and BOTH Fleet Mode A / Mode B + Stage 5 sliders JS parity against Python solvers
                harness = (
                    "const fs=require('fs');const p=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));"
                    "const nodes={};const fcBtns=[];const r0Btns=[];const fbBtns=[];"
                    "function mk(id){if(!nodes[id])nodes[id]={id,textContent:'',value:p.sliders[id]||'',children:[],attrs:{},listeners:{},"
                    "classList:{add(){},remove(){},toggle(){}},setAttribute(k,v){this.attrs[k]=String(v);},"
                    "getAttribute(k){return this.attrs[k]||null;},appendChild(c){this.children.push(c);return c;},"
                    "removeChild(c){this.children=this.children.filter(x=>x!==c);},"
                    "addEventListener(ev,fn){(this.listeners[ev]=this.listeners[ev]||[]).push(fn);},"
                    "dispatch(ev){(this.listeners[ev]||[]).forEach(fn=>fn());},"
                    "get firstChild(){return this.children[0]||null;}};return nodes[id];}"
                    "['V0','V1','V2','V3','V4'].forEach(v=>{const b=mk('fc-btn-'+v);b.setAttribute('data-fc-variant',v);fcBtns.push(b);});"
                    "['S1_midwest_silty_loam','S2_texas_expansive_clay','S3_florida_high_wt_sand','S4_rocky_boulder_slope','S5_southwest_caliche_hardpan','S6_pnw_wet_glacial_till_peat'].forEach(s=>{const b=mk('r0-btn-'+s);b.setAttribute('data-r0-site',s);r0Btns.push(b);});"
                    "['mode_a_commodity_pv_panels','mode_b_c3_laminated_pv'].forEach(m=>{const b=mk('fb-btn-'+m);b.setAttribute('data-fb-mode',m);fbBtns.push(b);});"
                    "mk('acms-v2-data').textContent=p.data;mk('acms-v2-rigs').textContent=p.rigs;"
                    "global.document={getElementById:mk,querySelectorAll:(sel)=>sel==='.fc-var-btn'?fcBtns:(sel==='.r0-site-btn'?r0Btns:(sel==='.fb-mode-btn'?fbBtns:[])),"
                    "createElement:()=>mk('_e'+Math.random()),createElementNS:()=>mk('_s'+Math.random())};"
                    "eval(p.js);"
                    "const out={r3:nodes['r3-readout'].textContent,r4:nodes['r4-readout'].textContent,"
                    "r5:nodes['r5-readout'].textContent,fcByVar:{},r0BySite:{},fbByMode:{}};"
                    "fcBtns.forEach(b=>{b.dispatch('click');const v=b.getAttribute('data-fc-variant');"
                    "const tbody=nodes['fc-cells-tbody'];"
                    "const rows=tbody.children.map(tr=>tr.children.map(td=>td.textContent));"
                    "out.fcByVar[v]={readout:nodes['fc-readout'].textContent,heading:nodes['fc-cells-heading'].textContent,rows};});"
                    "r0Btns.forEach(b=>{b.dispatch('click');const s=b.getAttribute('data-r0-site');"
                    "out.r0BySite[s]=nodes['r0-readout'].textContent;});"
                    "nodes['r0-slope-slider'].value='14.5';nodes['r0-slope-slider'].dispatch('input');"
                    "out.r0SlopeTrip=nodes['r0-readout'].textContent;"
                    "nodes['r0-slope-slider'].value='2.0';nodes['r0-torque-slider'].value='20.0';nodes['r0-torque-slider'].dispatch('input');"
                    "out.r0TorqueTrip=nodes['r0-readout'].textContent;"
                    "fbBtns.forEach(b=>{b.dispatch('click');const m=b.getAttribute('data-fb-mode');"
                    "const rows=nodes['fb-closure-tbody'].children.map(tr=>tr.children.map(td=>td.textContent));"
                    "out.fbByMode[m]={readout:nodes['fb-readout'].textContent,rows};});"
                    "nodes['fb-mansions-slider'].value='5000';nodes['fb-mansions-slider'].dispatch('input');"
                    "out.fb5000=nodes['fb-readout'].textContent;"
                    "nodes['r5-f0-slider'].value='0.46';nodes['r5-f0-slider'].dispatch('input');"
                    "out.r5HighF0=nodes['r5-readout'].textContent;"
                    "console.log(JSON.stringify(out));"
                )
                in_path = Path(tmp) / "parity.json"
                run_path = Path(tmp) / "parity.js"
                in_path.write_text(
                    json.dumps({"data": data_m.group(1), "rigs": rigs_m.group(1), "js": scripts[0], "sliders": sliders}),
                    encoding="ascii",
                )
                run_path.write_text(harness, encoding="ascii")
                p_run = subprocess.run(["node", str(run_path), str(in_path)], capture_output=True, text=True, check=False)
                self.assertEqual(p_run.returncode, 0, p_run.stderr)
                readouts = json.loads(p_run.stdout)
                self.assertIn("Live=7.64 mm", readouts["r3"])
                self.assertIn("Splice 0.053", readouts["r3"])
                self.assertIn("Open-Loop=16.72 mm", readouts["r3"])
                self.assertIn("[PASS SIM]", readouts["r3"])
                self.assertIn("Tip SF=1.86", readouts["r4"])
                self.assertIn("Bearing=0.173 MPa", readouts["r4"])
                self.assertIn("T10 Tow SF=3.22", readouts["r4"])
                self.assertIn("[PASS SIM]", readouts["r4"])
                self.assertIn("Peak PT=1538.4 MPa", readouts["r5"])
                self.assertIn("Lambda_c=2.30", readouts["r5"])
                self.assertIn("Toe=8.36 MPa", readouts["r5"])
                self.assertIn("Slide/Rock SF=2.35", readouts["r5"])
                self.assertIn("[PASS SIM]", readouts["r5"])
                self.assertIn("[FAIL]", readouts["r5HighF0"])

                # H-1 & L-3 regression: verify exact JS-vs-Python parity across ALL 5 variants V0..V4
                from open_construction_equipment.acms_v2_feedstock_cells import solve_feedstock_cells_hub
                hub = solve_feedstock_cells_hub()
                for vid in ("V0", "V1", "V2", "V3", "V4"):
                    roll = hub["variantRollups"][vid]
                    v_out = readouts["fcByVar"][vid]
                    self.assertIn(f"bottleneck {roll['bottleneckCellId']} {roll['bottleneckCellHours_h']:.1f} h", v_out["readout"])
                    self.assertIn(f"{roll['annualBuildingsPerHub']:.1f} bldgs/yr", v_out["readout"])
                    self.assertIn(f"{roll['iso20ftPods20tGate']} ISO Pods", v_out["readout"])
                    self.assertIn(f"Closed Floor ${roll['closedLoopFloorLow_USD']:.0f}", v_out["readout"])
                    self.assertIn(vid, v_out["heading"])
                    self.assertEqual(len(v_out["rows"]), 5)
                    for idx, c in enumerate(roll["cells"]):
                        self.assertEqual(v_out["rows"][idx][0], c["cellId"])
                        self.assertEqual(v_out["rows"][idx][4], f"{c['energyPerBuilding_MWh']:.2f} MWh")
                        self.assertEqual(v_out["rows"][idx][5], f"{c['cycleHoursPerBuilding_h']:.1f} h")

                # Wave 8 JS-vs-Python parity across ALL 6 Rig 0 archetypes S1..S6 + 14.5 deg rollover trip
                from open_construction_equipment.acms_v2_rig0 import solve_rig0_mearth_site_mechanics
                r0_mech = solve_rig0_mearth_site_mechanics()
                for arch in r0_mech["siteArchetypes"]:
                    txt = readouts["r0BySite"][arch["siteCode"]]
                    self.assertIn(f"Dyn SF_roll={arch['crawlerDynamicRolloverSF']:.3f}", txt)
                    self.assertIn(f"LC3 {arch['adaptedLc3Pct']:.1f}%", txt)
                    self.assertIn("[PASS SIM]", txt)
                self.assertIn("[SAFE_HOLD TRIP]", readouts["r0SlopeTrip"])
                self.assertIn("Dyn SF_roll=1.404", readouts["r0SlopeTrip"])
                # Round 1 #6 regression: torque 20.0 kNm / 22.0 kNm = 0.909 > 0.85 must fail parity with Python!
                self.assertIn("[SAFE_HOLD TRIP]", readouts["r0TorqueTrip"])

                # Wave 8 JS-vs-Python parity across BOTH Fleet Mode A & Mode B + 5,000-mansion Stage 5 scale
                from open_construction_equipment.acms_v2_fleet_bootstrap import solve_fleet_bootstrap_and_swarm
                fb_py = solve_fleet_bootstrap_and_swarm()
                for m_key in ("mode_a_commodity_pv_panels", "mode_b_c3_laminated_pv"):
                    c3_py = fb_py["modeComparison3Year"][m_key]
                    cl_py = fb_py["modeComparisonClosures"][m_key]
                    m_out = readouts["fbByMode"][m_key]
                    self.assertIn(f"Hub Close={cl_py['daughterHub']['hubMadeNonBallastFraction'] * 100.0:.1f}%", m_out["readout"])
                    self.assertIn(f"Yr1={c3_py['year1ActiveHubs']} hubs ({c3_py['year1CumulativeV2Mansions']} V2)", m_out["readout"])
                    self.assertIn(f"Yr3={c3_py['endActiveHubs']} hubs ({c3_py['endCumulativeV2Mansions']} V2", m_out["readout"])
                    self.assertIn("3 vans @ 36.88% util", m_out["readout"])
                    self.assertIn("P1 99th=2.15 h (2x surge 3.04 h <=4.0 h)", m_out["readout"])
                    self.assertEqual(len(m_out["rows"]), 9)
                self.assertIn("Stage 5 (5000 mansions): 13 vans @ 42.55% util", readouts["fb5000"])

    def test_cli_modes_and_error_guards(self) -> None:
        with tempfile.TemporaryDirectory(prefix="oce-v2-cli-") as tmp:
            tmp_path = Path(tmp)
            # --check against committed HTML
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--check"])
            self.assertEqual(rc, 0, err.getvalue())

            # --physics --json
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--physics", "--output-dir", str(tmp_path / "p"), "--json"])
            self.assertEqual(rc, 0, err.getvalue())
            p_doc = json.loads(out.getvalue())
            self.assertTrue(p_doc["all11ContradictionsClosedInV2"])

            # --compile V3 --mjcf-out --json
            mjcf_path = tmp_path / "v3.xml"
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(
                    ["acms-v2", "--compile", "V3", "--mjcf-out", str(mjcf_path), "--output-dir", str(tmp_path / "c"), "--json"]
                )
            self.assertEqual(rc, 0, err.getvalue())
            c_doc = json.loads(out.getvalue())
            self.assertEqual(c_doc["variantId"], "V3")
            self.assertTrue(mjcf_path.is_file())

            # --simulate --json
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--simulate", "--output-dir", str(tmp_path / "s"), "--json"])
            self.assertEqual(rc, 0, err.getvalue())
            self.assertTrue(json.loads(out.getvalue())["allScenariosPassed"])

            # --all --json
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--all", "--output-dir", str(tmp_path / "a"), "--json"])
            self.assertEqual(rc, 0, err.getvalue())
            a_doc = json.loads(out.getvalue())
            self.assertEqual(a_doc["schema"], ACMS_V2_SUITE_SCHEMA)

            # --studio --out to tmp file
            html_out = tmp_path / "studio.html"
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["acms-v2", "--studio", "--out", str(html_out)])
            self.assertEqual(rc, 0, err.getvalue())
            self.assertTrue(html_out.is_file())

            # Symlink root / parent confinement fail closed with exit 2
            sym_root = tmp_path / "sym_root"
            sym_root.symlink_to(ROOT)
            sym_dir = tmp_path / "sym_out_dir"
            target_dir = tmp_path / "real_out_dir"
            target_dir.mkdir()
            sym_dir.symlink_to(target_dir)

            # Invalid combinations & symlink escapes fail closed with exit 2
            for bad_args in (
                ["acms-v2", "--mjcf-out", str(mjcf_path)],
                ["acms-v2", "--check", "--out", str(html_out)],
                ["acms-v2", "--physics", "--simulate"],
                ["acms-v2", "--studio", "--check"],
                ["acms-v2", "--studio", "--physics"],
                ["acms-v2", "--studio", "--all"],
                ["acms-v2", "--check", "--all"],
                ["acms-v2", "--studio", "--output-dir", str(tmp_path / "bad_out")],
                ["acms-v2", "--physics", "--root", str(ROOT)],
                ["acms-v2", "--studio", "--root", str(ROOT), "--out", str(html_out)],
                ["acms-v2", "--studio", "--root", str(sym_root), "--out", str(sym_root / "escape.html")],
                ["acms-v2", "--check", "--root", str(sym_root)],
                ["acms-v2", "--studio", "--out", str(sym_dir / "escape.html")],
            ):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = cli.main(bad_args)
                self.assertEqual(rc, 2, f"expected fail-closed exit 2 for {bad_args}")


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
import base64
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

from open_construction_equipment import cli
from open_construction_equipment.explorer import (
    EXPLORER_BUNDLE_REL,
    EXPLORER_HTML_REL,
    PORTFOLIO_SUMMARY_REL,
    build_all_explorer_artifacts,
    render_explorer_html,
)
from open_construction_equipment.validation import (
    _false_owner_attribution,
    repository_root,
    validate_repository,
)

ROOT = repository_root()


def _copy_full_checkout(destination: Path) -> Path:
    for name in ("configs", "docs", "examples", "hardware", "maintenance", "manufacturing", "projects", "schemas"):
        shutil.copytree(ROOT / name, destination / name)
    shutil.copytree(ROOT / "src", destination / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for filename in ("LICENSE", "NOTICE.md", "README.md", "pyproject.toml"):
        shutil.copyfile(ROOT / filename, destination / filename)
    return destination


class ExplorerAndPortfolioSummaryTests(unittest.TestCase):
    def test_committed_artifacts_match_deterministic_generator_byte_for_byte(self):
        run_a = build_all_explorer_artifacts(ROOT)
        run_b = build_all_explorer_artifacts(ROOT)
        self.assertEqual(run_a, run_b)
        for rel, expected_bytes in run_a.items():
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"missing committed artifact: {rel}")
            self.assertEqual(path.read_bytes(), expected_bytes, f"committed artifact drifted: {rel}")

    def test_explorer_html_safety_boundaries_accessibility_and_embedded_json(self):
        bundle_bytes = (ROOT / EXPLORER_BUNDLE_REL).read_bytes()
        html_bytes = (ROOT / EXPLORER_HTML_REL).read_bytes()
        bundle_text = bundle_bytes.decode("ascii")
        html_text = html_bytes.decode("ascii")
        bundle = json.loads(bundle_text)

        self.assertTrue(bundle_text.isascii())
        self.assertTrue(html_text.isascii())
        self.assertIn("SPDX-License-Identifier: CC-BY-SA-4.0", html_text)
        self.assertFalse(_false_owner_attribution(bundle_text))
        self.assertFalse(_false_owner_attribution(html_text))

        # Zero external URLs, zero CDN links, zero ../ links, zero host-specific paths.
        self.assertIsNone(re.search(r"https?://|//cdn\.|<script\b[^>]*\bsrc=|<link\b[^>]*\bhref=|@import\s+url", html_text, re.I))
        self.assertNotIn("../", html_text)
        self.assertNotIn("../", bundle_text)
        for text in (bundle_text, html_text):
            self.assertIsNone(
                re.search(r"/home/|/workspace/|/Users/|[A-Za-z]:\\Users\\|file://", text, re.I)
            )

        # Dynamic SHA-256 CSP header matching exact inline executable <script> body.
        csp_match = re.search(
            r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">',
            html_text,
        )
        self.assertIsNotNone(csp_match)
        assert csp_match is not None
        csp_val = csp_match.group(1)
        for directive in (
            "default-src 'none'",
            "img-src 'self' data:",
            "style-src 'unsafe-inline'",
            "base-uri 'none'",
            "form-action 'none'",
        ):
            self.assertIn(directive, csp_val)
        exec_script_match = re.search(r"<script>(.*?)</script>", html_text, re.S)
        self.assertIsNotNone(exec_script_match)
        assert exec_script_match is not None
        expected_script_sha = base64.b64encode(
            hashlib.sha256(exec_script_match.group(1).encode("ascii")).digest()
        ).decode("ascii")
        self.assertIn(f"script-src 'sha256-{expected_script_sha}'", csp_val)
        script_src_part = next(part for part in csp_val.split(";") if "script-src" in part)
        self.assertNotIn("'unsafe-inline'", script_src_part)

        # Compact acms01_summary & Study 1-2 ~1.05 MB trace exclusion in explorer-bundle.json.
        self.assertEqual(bundle["repository_invariants"]["tracked_openscad_source_count"], 55)
        for trace_token in (
            "material-to-mansion/service-bay/1",
            "material-to-mansion/room-assembly/1",
            '"traces"',
            '"frames"',
        ):
            self.assertNotIn(trace_token, bundle_text)
        acms_sum = bundle["acms01_summary"]
        self.assertEqual(acms_sum["verdict"], "DOES NOT SERVE")
        self.assertIs(acms_sum["bunker_habitable"], False)
        self.assertEqual(acms_sum["gates_signed"], 0)
        self.assertEqual(acms_sum["gates_total"], 12)
        self.assertEqual(acms_sum["gates_unsigned"], 12)
        self.assertEqual(acms_sum["matrix_counts"], {"MET": 2, "PARTLY": 18, "NOT MET": 8})
        self.assertEqual(acms_sum["dd03_materials_count"], 17)
        self.assertEqual(acms_sum["equipment_classes_count"], 39)
        self.assertEqual(acms_sum["p1_verification_rigs_count"], 10)
        self.assertEqual(acms_sum["engineering_contradictions_count"], 10)
        self.assertEqual(acms_sum["supply_contradictions_count"], 3)
        self.assertEqual(acms_sum["live_catalog_equipment_count"], 27)
        self.assertEqual(acms_sum["live_shop_tools_count"], 17)
        self.assertEqual(acms_sum["live_shared_parts_count"], 26)
        for link in acms_sum["studio_links"]:
            self.assertNotIn("..", link["href"])

        # Embedded JSON is compact single-line (no pretty-print bloat) and parses identically to docs/data/explorer-bundle.json.
        data_match = re.search(
            r'<script id="oce-explorer-data" type="application/json">\n(.*?)\n  </script>',
            html_text,
            re.S,
        )
        self.assertIsNotNone(data_match)
        assert data_match is not None
        self.assertNotIn("\n", data_match.group(1))
        self.assertEqual(json.loads(data_match.group(1)), bundle)

        # Accessible WAI-ARIA tab structure & prominent safety/preview boundaries.
        for token in (
            'name="color-scheme" content="light dark"',
            'class="skip-link"',
            'role="tablist"',
            'role="tab"',
            'aria-controls="panel-overview"',
            'aria-controls="panel-showroom"',
            'aria-controls="panel-catalog"',
            'aria-controls="panel-preview"',
            'aria-controls="panel-mpg-sim"',
            'id="tab-mpg-sim"',
            'id="panel-mpg-sim"',
            'aria-controls="panel-acms"',
            'id="tab-acms"',
            'id="panel-acms"',
            "acms-supply-equipment.html",
            "acms-engineering.html",
            "acms-workcell.html",
            'role="tabpanel"',
            ".panel-inner:empty",
            "<noscript>",
            "SIMULATED_UNREVIEWED",
            "CONCEPT ONLY",
            "CLIENT_PREVIEW_UNREVIEWED",
            "OCE-MPG-01",
            "Reset all sliders to pinned baseline",
            "BG-001",
        ):
            self.assertIn(token, html_text)

        # Defense-in-depth against </script> and <!-- HTML comment-open breakout inside embedded JSON.
        mutated = copy.deepcopy(bundle)
        mutated["notice"] = "Test </script><script>alert(1)</script> <!-- comment --> breakout guard"
        rendered = render_explorer_html(mutated)
        self.assertNotIn("</script><script>alert(1)</script>", rendered)
        self.assertNotIn("<!-- comment -->", rendered)
        escaped_match = re.search(
            r'<script id="oce-explorer-data" type="application/json">\n(.*?)\n  </script>',
            rendered,
            re.S,
        )
        self.assertIsNotNone(escaped_match)
        assert escaped_match is not None
        self.assertEqual(json.loads(escaped_match.group(1))["notice"], mutated["notice"])

        # Verify CSS layout/overflow guards for Showroom inspector, KPI cards, and Kit Consolidation Planner.
        style_match = re.search(r"<style>(.*?)</style>", html_text, re.S)
        self.assertIsNotNone(style_match)
        assert style_match is not None
        css_text = style_match.group(1)

        def _css_blocks(selector: str) -> str:
            matches = re.findall(
                r"(?:^|\n|,)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}",
                css_text,
                re.S,
            )
            self.assertTrue(matches, f"missing CSS rule for {selector}")
            return "\n".join(matches)

        self.assertIn("min-width: 0;", _css_blocks(".sr-stage-grid > *"))
        for sel in (
            ".sr-inspector",
            ".sr-kv",
            ".sr-kv dd",
            ".kpi",
            ".kpi-value",
            ".sr-kit-name",
            ".card",
            ".panel-inner",
            ".banner",
            ".slider-group",
        ):
            block = _css_blocks(sel)
            self.assertIn("min-width: 0;", block, f"{sel} missing min-width: 0")
            self.assertIn("overflow-wrap: anywhere;", block, f"{sel} missing overflow-wrap: anywhere")
        self.assertIn("container-type: inline-size;", _css_blocks(".sr-inspector"))
        self.assertIn("minmax(0, auto) minmax(0, 1fr)", _css_blocks(".sr-kv"))
        table_wrap_css = _css_blocks(".sr-inspector .table-wrap")
        self.assertIn("min-width: 0;", table_wrap_css)
        self.assertIn("max-width: 100%;", table_wrap_css)
        self.assertIn("overflow-x: auto;", table_wrap_css)
        self.assertIn("container-type: inline-size;", table_wrap_css)
        self.assertIn("max-block-size: none;", table_wrap_css)
        self.assertIn("overflow-wrap: normal;", _css_blocks(".table-wrap"))
        self.assertIn("@container (max-width: 540px)", css_text)
        self.assertIn("content: attr(data-label);", css_text)
        self.assertIn("minmax(min(195px, 100%), 1fr)", _css_blocks(".kpi-grid"))
        self.assertIn("display: block;", _css_blocks(".kpi-unit"))
        self.assertIn("overflow-wrap: anywhere;", _css_blocks(".kpi-unit"))
        self.assertIn("margin: 0;", _css_blocks('input[type="range"]'))
        self.assertIn("@media print", css_text)
        self.assertIn("--accent-contrast:", css_text)
        self.assertRegex(
            css_text,
            r"\.sr-inspector pre,\s*\.sr-inspector code,\s*\.sr-inspector \.sr-code,\s*\.sr-inspector table\s*\{[^}]*min-width:\s*0;[^}]*overflow-wrap:\s*anywhere;",
        )
        self.assertNotIn("eq.name.slice(", html_text)

    def test_explorer_inline_javascript_passes_node_check(self):
        if shutil.which("node") is None:
            self.skipTest("node is not installed")
        html_text = (ROOT / EXPLORER_HTML_REL).read_text(encoding="ascii")
        js_match = re.search(r"<script>\n(.*?)\n  </script>", html_text, re.S)
        self.assertIsNotNone(js_match)
        assert js_match is not None
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="ascii", delete=True) as handle:
            handle.write(js_match.group(1))
            handle.flush()
            proc = subprocess.run(["node", "--check", handle.name], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_explorer_inline_javascript_executes_in_node_dom_harness(self):
        if shutil.which("node") is None:
            self.skipTest("node is not installed")
        html_text = (ROOT / EXPLORER_HTML_REL).read_text(encoding="ascii")
        data_match = re.search(
            r'<script id="oce-explorer-data" type="application/json">\n(.*?)\n  </script>',
            html_text,
            re.S,
        )
        js_match = re.search(r"<script>\n(.*?)\n  </script>", html_text, re.S)
        self.assertIsNotNone(data_match)
        self.assertIsNotNone(js_match)
        assert data_match is not None and js_match is not None

        tab_specs = re.findall(
            r'<button type="button" role="tab" id="([^"]+)" aria-controls="([^"]+)" aria-selected="([^"]+)" tabindex="([^"]+)">',
            html_text,
        )
        self.assertEqual(len(tab_specs), 11)
        self.assertEqual(tab_specs[-2][0], "tab-mpg-sim")
        self.assertEqual(tab_specs[-2][1], "panel-mpg-sim")
        self.assertEqual(tab_specs[-1][0], "tab-acms")
        self.assertEqual(tab_specs[-1][1], "panel-acms")

        harness = r"""
const vm = require("vm");
const fs = require("fs");
const payload = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const renderMode = process.argv[3] || "webgl2";

const byId = Object.create(null);
const allElements = [];
const downloaded = Object.create(null);
const glStats = {
  shadersCompiled: 0,
  programsLinked: 0,
  drawCalls: 0,
  trianglesDrawn: 0,
  linesDrawn: 0,
  uniformColors: [],
  bufferUploads: 0,
};
const ctx2dStats = { fillCalls: 0, strokeCalls: 0, fillTextCalls: 0, hudTextCalls: 0 };
let mockViewportWidth = 960;
let lastFrameDimTexts = [];
let lastFrameHudRects = [];
let rafCounter = 0;
const activeRafs = new Set();
let cancelRafCount = 0;

function make2dContext(isHud) {
  return {
    fillStyle: "",
    strokeStyle: "",
    lineWidth: 1,
    font: "",
    textAlign: "left",
    setTransform() { lastFrameDimTexts = []; lastFrameHudRects = []; },
    clearRect() { if (isHud) { lastFrameDimTexts = []; lastFrameHudRects = []; } },
    fillRect(x, y, w, h) {
      if (!isHud) ctx2dStats.fillCalls++;
      if (isHud || (h <= 24 && w > 16)) {
        lastFrameHudRects.push({ x, y, w, h });
      }
    },
    createLinearGradient() { return { addColorStop() {} }; },
    beginPath() {},
    moveTo() {},
    lineTo() {},
    closePath() {},
    fill() { if (!isHud) ctx2dStats.fillCalls++; },
    stroke() { if (!isHud) ctx2dStats.strokeCalls++; },
    measureText(s) {
      const m = /(\d+(?:\.\d+)?)px/.exec(String(this.font));
      const px = m ? Number(m[1]) : 11;
      return { width: String(s).length * px * 0.61 };
    },
    fillText(txt) {
      if (/^\d+\.\d{2}x\d+\.\d{2}x\d+\.\d{2} m$/.test(String(txt))) {
        lastFrameDimTexts.push(String(txt));
      }
      if (isHud) ctx2dStats.hudTextCalls++;
      else ctx2dStats.fillTextCalls++;
    },
  };
}

function makeWebGLContext() {
  return {
    ARRAY_BUFFER: 34962,
    STATIC_DRAW: 35044,
    DYNAMIC_DRAW: 35048,
    FLOAT: 5126,
    TRIANGLES: 4,
    LINES: 1,
    VERTEX_SHADER: 35633,
    FRAGMENT_SHADER: 35632,
    COMPILE_STATUS: 35713,
    LINK_STATUS: 35714,
    DEPTH_TEST: 2929,
    LEQUAL: 515,
    CULL_FACE: 2884,
    BACK: 1029,
    BLEND: 3042,
    SRC_ALPHA: 770,
    ONE_MINUS_SRC_ALPHA: 771,
    COLOR_BUFFER_BIT: 16384,
    DEPTH_BUFFER_BIT: 256,
    createShader(t) { return { t }; },
    shaderSource() {},
    compileShader() { glStats.shadersCompiled++; },
    getShaderParameter() { return true; },
    createProgram() { return {}; },
    attachShader() {},
    linkProgram() { glStats.programsLinked++; },
    getProgramParameter() { return true; },
    useProgram() {},
    createBuffer() { return {}; },
    bindBuffer() {},
    bufferData(target, data) { glStats.bufferUploads++; },
    getAttribLocation(p, name) { return name === "aPos" ? 0 : 1; },
    getUniformLocation(p, name) { return { name }; },
    enableVertexAttribArray() {},
    vertexAttribPointer() {},
    uniformMatrix4fv() {},
    uniformMatrix3fv() {},
    uniform1f() {},
    uniform3f(loc, x, y, z) {
      if (![x, y, z].every(Number.isFinite)) {
        throw new Error("non-finite WebGL uniform3f: " + [x, y, z].join(","));
      }
    },
    uniform4f(loc, r, g, b, a) {
      if (![r, g, b, a].every(Number.isFinite)) {
        throw new Error("non-finite WebGL uniform4f: " + [r, g, b, a].join(","));
      }
      glStats.uniformColors.push([r, g, b, a]);
    },
    viewport() {},
    clearColor() {},
    clear() {},
    enable() {},
    disable() {},
    cullFace() {},
    depthFunc() {},
    depthMask() {},
    blendFunc() {},
    drawArrays(mode, first, count) {
      glStats.drawCalls++;
      if (mode === 4) glStats.trianglesDrawn += count / 3;
      else if (mode === 1) glStats.linesDrawn += count / 2;
    },
  };
}

class FakeNode {
  constructor(tag, ns) {
    this.tagName = String(tag).toLowerCase();
    this.namespaceURI = ns || "http://www.w3.org/1999/xhtml";
    this.attrs = Object.create(null);
    this.children = [];
    this.listeners = Object.create(null);
    this._text = "";
    this.className = "";
    this.hidden = false;
    this.tabIndex = 0;
    this.value = "";
    this.checked = false;
    this.focused = false;
    this.width = 960;
    this.height = 540;
    this.style = Object.create(null);
    this._gl = null;
    this._ctx2d = null;
    allElements.push(this);
  }
  get id() { return this.attrs.id || ""; }
  set id(v) { this.attrs.id = String(v); byId[this.attrs.id] = this; }
  get innerHTML() { return ""; }
  set innerHTML(v) { this._text = String(v); this.children = []; }
  getContext(kind) {
    if (this.id === "showroom-hud" && kind === "2d") {
      if (!this._ctx2d) this._ctx2d = make2dContext(true);
      return this._ctx2d;
    }
    if (kind === "webgl2" || kind === "webgl") {
      if (renderMode === "webgl2") {
        if (!this._gl) this._gl = makeWebGLContext();
        return this._gl;
      }
      return null;
    }
    if (kind === "2d") {
      if (!this._ctx2d) this._ctx2d = make2dContext(false);
      return this._ctx2d;
    }
    return null;
  }
  getBoundingClientRect() { return { left: 0, top: 0, width: mockViewportWidth, height: Math.round(mockViewportWidth * 9 / 16) }; }
  setPointerCapture() {}
  releasePointerCapture() {}
  click() {
    if (this.tagName === "a" && this.attrs.download && this.attrs.href) {
      downloaded[this.attrs.download] = blobStore[this.attrs.href] || "";
    }
  }
  get textContent() {
    if (this.children.length === 0) return this._text;
    return this._text + this.children.map((c) => c.textContent).join("");
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  setAttribute(k, v) {
    const s = String(v);
    this.attrs[k] = s;
    if (k === "id") byId[s] = this;
    if (k === "value") this.value = s;
    if (k === "tabindex") this.tabIndex = Number(s);
    if (k === "type" && s === "checkbox") this.type = "checkbox";
  }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  appendChild(child) { this.children.push(child); return child; }
  removeChild(child) {
    const idx = this.children.indexOf(child);
    if (idx >= 0) this.children.splice(idx, 1);
    return child;
  }
  addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
  dispatchEvent(type, ev) {
    const fns = this.listeners[type] || [];
    for (const fn of fns) fn(ev || { type, preventDefault() {} });
  }
  focus() { this.focused = true; }
}

const blobStore = Object.create(null);
let blobSeq = 0;
class FakeBlob {
  constructor(parts) { this.text = (parts || []).join(""); }
}
const fakeURL = {
  createObjectURL(blob) {
    const u = "blob:fake-" + (++blobSeq);
    blobStore[u] = blob.text;
    return u;
  },
  revokeObjectURL() {},
};

const tabs = payload.tabSpecs.map(([id, controls, selected, tabindex]) => {
  const btn = new FakeNode("button");
  btn.setAttribute("role", "tab");
  btn.setAttribute("id", id);
  btn.setAttribute("aria-controls", controls);
  btn.setAttribute("aria-selected", selected);
  btn.setAttribute("tabindex", tabindex);
  return btn;
});

for (const [, panelId, selected] of payload.tabSpecs) {
  const panel = new FakeNode("div");
  panel.setAttribute("id", panelId);
  panel.setAttribute("role", "tabpanel");
  panel.hidden = selected !== "true";
  const contentId = panelId.replace(/^panel-/, "content-");
  const inner = new FakeNode("div");
  inner.setAttribute("id", contentId);
  panel.appendChild(inner);
}

const dataNode = new FakeNode("script");
dataNode.setAttribute("id", "oce-explorer-data");
dataNode.textContent = payload.jsonText;

const svgTmpl = new FakeNode("template");
svgTmpl.setAttribute("id", "oce-svg-ns");
const svgChild = new FakeNode("svg", "http://www.w3.org/2000/svg");
svgTmpl.content = { firstElementChild: svgChild };

const bodyNode = new FakeNode("body");
const docListeners = Object.create(null);
const documentObj = {
  body: bodyNode,
  hidden: false,
  getElementById(id) { return byId[id] || null; },
  querySelectorAll(sel) {
    if (sel === '[role="tab"]') return tabs.slice();
    return [];
  },
  addEventListener(type, fn) { (docListeners[type] = docListeners[type] || []).push(fn); },
  createElement(tag) { return new FakeNode(tag); },
  createElementNS(ns, tag) { return new FakeNode(tag, ns); },
  createTextNode(text) {
    const n = new FakeNode("#text");
    n._text = String(text);
    return n;
  },
};

const winObj = {
  devicePixelRatio: 1,
  matchMedia() { return { matches: false, addEventListener() {} }; },
  addEventListener() {},
  requestAnimationFrame(cb) {
    const id = ++rafCounter;
    activeRafs.add(id);
    return id;
  },
  cancelAnimationFrame(id) {
    if (activeRafs.delete(id)) cancelRafCount++;
  },
};

vm.runInNewContext(payload.jsText, {
  document: documentObj,
  window: winObj,
  requestAnimationFrame: winObj.requestAnimationFrame,
  cancelAnimationFrame: winObj.cancelAnimationFrame,
  Blob: FakeBlob,
  URL: fakeURL,
  Float32Array,
  Uint8Array,
  Number, Math, String, Object, Array, JSON, Date, parseInt, parseFloat, btoa,
  performance: { now() { return 0; } },
});

const panelTexts = {};
for (const [, panelId] of payload.tabSpecs) {
  const inner = byId[panelId.replace(/^panel-/, "content-")];
  panelTexts[panelId] = inner.textContent;
}

// Verify keyboard tab navigation: ArrowRight -> showroom, End -> acms, Home -> overview, ArrowLeft -> acms.
const lastIdx = tabs.length - 1;
tabs[0].dispatchEvent("keydown", { key: "ArrowRight", preventDefault() {} });
const afterRight = tabs.map((t) => [t.id, t.getAttribute("aria-selected"), byId[t.getAttribute("aria-controls")].hidden]);
tabs[1].dispatchEvent("keydown", { key: "End", preventDefault() {} });
const afterEnd = tabs.map((t) => [t.id, t.getAttribute("aria-selected"), byId[t.getAttribute("aria-controls")].hidden]);
tabs[lastIdx].dispatchEvent("keydown", { key: "Home", preventDefault() {} });
tabs[0].dispatchEvent("keydown", { key: "ArrowLeft", preventDefault() {} });
const afterWrapLeft = tabs[lastIdx].getAttribute("aria-selected") === "true" && !byId["panel-acms"].hidden;

// Switch back to Showroom tab and exercise full 3D controls, toggles, animation teardown, picking, & downloads.
tabs[1].dispatchEvent("click");
const srModeIndiv = byId["sr-mode-individual"];
const srEquip = byId["sr-equipment"];
const srApp = byId["sr-application"];
const srPart = byId["sr-shared-part"];
let showroomInspectorText = "";
if (srModeIndiv && srEquip && srApp && srPart) {
  srModeIndiv.dispatchEvent("click");
  srEquip.value = "OCE-MPG-01";
  srEquip.dispatchEvent("change");
  srApp.value = "APP-MPG-TOWER-4L2B";
  srApp.dispatchEvent("change");
  srPart.value = "PART-HYD-PUMP-10KW";
  srPart.dispatchEvent("change");
  showroomInspectorText = byId["sr-inspector"] ? byId["sr-inspector"].textContent : "";
}

// Toggle Wireframe, Clearance, Top camera preset, orbit drag, empty click clear, and animation teardown on tab switch.
const wfBtn = byId["sr-toggle-wireframe"];
let linesBeforeWire = glStats.linesDrawn;
if (wfBtn) { wfBtn.dispatchEvent("click"); }
let linesAfterWire = glStats.linesDrawn;
const clBtn = byId["sr-toggle-clearance"];
if (clBtn) { clBtn.dispatchEvent("click"); }
let linesAfterClearance = glStats.linesDrawn;
const vehBtn = byId["sr-toggle-vehicles"];
const vehPressedInit = vehBtn ? vehBtn.getAttribute("aria-pressed") : null;
if (vehBtn) { vehBtn.dispatchEvent("click"); }
const vehPressedAfterToggle = vehBtn ? vehBtn.getAttribute("aria-pressed") : null;
if (vehBtn) { vehBtn.dispatchEvent("click"); }
const dimBtn = byId["sr-toggle-dimensions"];
const dimPressedInit = dimBtn ? dimBtn.getAttribute("aria-pressed") : null;
if (dimBtn) { dimBtn.dispatchEvent("click"); }
const dimPressedAfterToggle = dimBtn ? dimBtn.getAttribute("aria-pressed") : null;
const topBtn = allElements.find((e) => e.tagName === "button" && e.textContent.trim() === "Top");
if (topBtn) topBtn.dispatchEvent("click");

// Verify horizontal cylinder orientation in client STL/OBJ download for OCE-COMP-01 (no double-swap below z=0!).
srEquip.value = "OCE-COMP-01";
srEquip.dispatchEvent("change");
if (byId["sr-dl-obj"]) byId["sr-dl-obj"].dispatchEvent("click");
const compObjText = downloaded["oce_oce-comp-01.obj"] || "";
srEquip.value = "OCE-ROVER-01";
srEquip.dispatchEvent("change");
if (byId["sr-dl-obj"]) byId["sr-dl-obj"].dispatchEvent("click");
const roverObjText = downloaded["oce_oce-rover-01.obj"] || "";
// Restore OCE-MPG-01 TOWER for remaining checks
srEquip.value = "OCE-MPG-01";
srEquip.dispatchEvent("change");
srApp.value = "APP-MPG-TOWER-4L2B";
srApp.dispatchEvent("change");

const canvas = byId["showroom-canvas"];
if (canvas) {
  canvas.dispatchEvent("pointerdown", { button: 0, pointerId: 1, clientX: 480, clientY: 260, shiftKey: false, preventDefault() {} });
  canvas.dispatchEvent("pointermove", { button: 0, pointerId: 1, clientX: 520, clientY: 240, shiftKey: false, preventDefault() {} });
  canvas.dispatchEvent("pointerup", { button: 0, pointerId: 1, clientX: 520, clientY: 240, preventDefault() {} });
  // Right-click (button 2) must not trigger pick or clear active selection.
  canvas.dispatchEvent("pointerdown", { button: 2, pointerId: 3, clientX: 5, clientY: 5, shiftKey: false, preventDefault() {} });
  canvas.dispatchEvent("pointerup", { button: 2, pointerId: 3, clientX: 5, clientY: 5, preventDefault() {} });
  // Empty primary click should clear selection without throwing.
  canvas.dispatchEvent("pointerdown", { button: 0, pointerId: 2, clientX: 5, clientY: 5, shiftKey: false, preventDefault() {} });
  canvas.dispatchEvent("pointerup", { button: 0, pointerId: 2, clientX: 5, clientY: 5, preventDefault() {} });
  canvas.dispatchEvent("wheel", { deltaY: -120, preventDefault() {} });
}

// Start animation, then switch tab away from Showroom to verify cancelAnimationFrame teardown!
const animBtn = byId["sr-anim-btn"];
let rafBeforeTabSwitch = 0;
let rafAfterTabSwitch = 0;
if (animBtn) {
  animBtn.dispatchEvent("click");
  rafBeforeTabSwitch = activeRafs.size;
  tabs[0].dispatchEvent("click");
  rafAfterTabSwitch = activeRafs.size;
}
tabs[1].dispatchEvent("click");

// Trigger in-browser OBJ, STL, glTF 2.0, and OpenSCAD downloads (individual + collective glTF).
for (const dlId of ["sr-dl-obj", "sr-dl-stl", "sr-dl-gltf", "sr-dl-scad"]) {
  const b = byId[dlId];
  if (b) b.dispatchEvent("click");
}
const indivGltfText = Object.entries(downloaded).find(([k]) => k.endsWith(".gltf"))?.[1] || "";

// Verify collective mode dimension callout filtering and zero HUD pill overlaps across desktop (960px),
// narrow desktop (577px), and mobile (320px), plus collective client glTF export for bit-exact float32 bounds.
function auditHudRects(rects, cssW) {
  const cssH = Math.max(200, Math.round((cssW * 9) / 16));
  const hdrBottom = cssW < 520 ? 22 : 27;
  let overlaps = 0;
  let hdrHits = 0;
  let clipped = 0;
  for (let i = 0; i < rects.length; i++) {
    const a = rects[i];
    if (a.y < hdrBottom) hdrHits++;
    if (a.x < 0 || a.y < 0 || a.x + a.w > cssW + 0.5 || a.y + a.h > cssH + 0.5) clipped++;
    for (let j = i + 1; j < rects.length; j++) {
      const b = rects[j];
      if (a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y) overlaps++;
    }
  }
  return { count: rects.length, overlaps, hdrHits, clipped };
}
let collectiveDimCountDesktop = 0;
let collectiveDimCountNarrow = 0;
let collectiveDimCountMobile = 0;
let hudAuditDesktop = null;
let hudAuditNarrow = null;
let hudAuditMobile = null;
let collectiveGltfText = "";
const srModeCol = byId["sr-mode-collective"];
if (srModeCol) {
  mockViewportWidth = 960;
  srModeCol.dispatchEvent("click");
  collectiveDimCountDesktop = lastFrameDimTexts.length;
  hudAuditDesktop = auditHudRects(lastFrameHudRects, 960);
  if (byId["sr-dl-gltf"]) byId["sr-dl-gltf"].dispatchEvent("click");
  collectiveGltfText = downloaded["oce_showroom_collective.gltf"] || "";
  mockViewportWidth = 577;
  srModeCol.dispatchEvent("click");
  collectiveDimCountNarrow = lastFrameDimTexts.length;
  hudAuditNarrow = auditHudRects(lastFrameHudRects, 577);
  mockViewportWidth = 320;
  srModeCol.dispatchEvent("click");
  collectiveDimCountMobile = lastFrameDimTexts.length;
  hudAuditMobile = auditHudRects(lastFrameHudRects, 320);
  mockViewportWidth = 960;
  if (srModeIndiv) srModeIndiv.dispatchEvent("click");
}

// Exercise Interactive Multi-Equipment Kit Consolidation Planner in Catalog tab.
const kitQtyCtl = byId["kit-qty-OCE-CTL-01"];
const kitQtyMpg = byId["kit-qty-OCE-MPG-01"];
let kitResultsText = "";
let kitCostKpiValue = "";
let kitCostUnitTexts = [];
const kitRenderedNames = allElements
  .filter((e) => e.tagName === "span" && e.className === "sr-kit-name")
  .map((e) => e.textContent);
const kitVariantOptionLabels = allElements
  .filter((e) => e.tagName === "select" && e.className.includes("sr-kit-variant"))
  .flatMap((s) => s.children.map((o) => o.textContent));
const inspectorTableDataLabels = [];
if (byId["sr-inspector"]) {
  const walkInsp = (n) => {
    if (n.tagName === "td" && n.getAttribute("data-label")) {
      inspectorTableDataLabels.push(n.getAttribute("data-label"));
    }
    for (const ch of n.children || []) walkInsp(ch);
  };
  walkInsp(byId["sr-inspector"]);
}
let kitBomRowCount = 0;
let kitExtraAddedText = "";
if (kitQtyCtl && kitQtyMpg) {
  kitQtyCtl.value = "1";
  kitQtyCtl.dispatchEvent("input");
  kitQtyMpg.value = "2";
  kitQtyMpg.dispatchEvent("input");
  // Add a second variant row (OCE-MPG-01 Chain Hoist) via the multi-variant builder.
  const extraEq = byId["kit-extra-eq"];
  const extraApp = byId["kit-extra-app"];
  const extraQty = byId["kit-extra-qty"];
  const extraAdd = byId["kit-extra-add"];
  if (extraEq && extraApp && extraQty && extraAdd) {
    extraEq.value = "OCE-MPG-01";
    extraEq.dispatchEvent("change");
    extraApp.value = "APP-MPG-ALL-CHAIN-2L3B";
    extraQty.value = "1";
    extraAdd.dispatchEvent("click");
    kitExtraAddedText = byId["cat-kit-extra-list"] ? byId["cat-kit-extra-list"].textContent : "";
  }
  const kitResultsNode = byId["cat-kit-results"];
  kitResultsText = kitResultsNode ? kitResultsNode.textContent : "";
  const collect = (node, acc) => {
    acc.push(node);
    for (const ch of node.children || []) collect(ch, acc);
  };
  const kitNodes = [];
  if (kitResultsNode) collect(kitResultsNode, kitNodes);
  const bomTable = kitNodes.find((n) => n.tagName === "table");
  if (bomTable) {
    const tbody = bomTable.children.find((c) => c.tagName === "tbody");
    kitBomRowCount = tbody ? tbody.children.length : 0;
  }
  const costKpi = kitNodes.find(
    (n) => n.className === "kpi" && n.children.some((c) => c.className === "kpi-label" && c.textContent === "Synthetic Kit Cost")
  );
  if (costKpi) {
    const valEl = costKpi.children.find((c) => c.className === "kpi-value");
    kitCostKpiValue = valEl ? valEl.textContent : "";
  }
  kitCostUnitTexts = kitNodes.filter((n) => n.className === "kpi-unit").map((n) => n.textContent);
}

// Exercise MPG-01 Puzzle & Detail 11th tab: scenario switch, step controls, 7-fault interlock sandbox, and DWG-MPG-01..03 switcher.
const mpgScSel = byId["mpg-sim-scenario"];
const mpgStepNext = byId["mpg-sim-next"];
const mpgStepPrev = byId["mpg-sim-prev"];
const mpgStepReset = byId["mpg-sim-reset"];
let mpgTowerStepText = "";
let mpgDiningAfterNext = "";
let mpgDiningAfterReset = "";
if (mpgScSel && mpgStepNext && mpgStepPrev && mpgStepReset) {
  mpgStepNext.dispatchEvent("click");
  mpgDiningAfterNext = byId["mpg-sim-live"] ? byId["mpg-sim-live"].textContent : "";
  mpgStepReset.dispatchEvent("click");
  mpgDiningAfterReset = byId["mpg-sim-live"] ? byId["mpg-sim-live"].textContent : "";
  mpgScSel.value = "tower-4l2b";
  mpgScSel.dispatchEvent("change");
  mpgStepNext.dispatchEvent("click");
  mpgTowerStepText = byId["mpg-sim-live"] ? byId["mpg-sim-live"].textContent : "";
  mpgScSel.value = "dining-rush";
  mpgScSel.dispatchEvent("change");
}
const mpgFaultSel = byId["mpg-fault-select"];
const mpgFaultInject = byId["mpg-fault-inject"];
const mpgFaultClear = byId["mpg-fault-clear"];
const mpgFaultBadReset = byId["mpg-fault-bad-reset"];
const mpgFaultReset = byId["mpg-fault-reset"];
let mpgFaultAfterInject = "";
let mpgFaultAfterClear = "";
let mpgFaultAfterBadReset = "";
let mpgFaultAfterGoodReset = "";
let mpgFaultLogFinal = "";
if (mpgFaultSel && mpgFaultInject && mpgFaultClear && mpgFaultBadReset && mpgFaultReset) {
  mpgFaultSel.value = "hose_burst";
  mpgFaultSel.dispatchEvent("change");
  mpgFaultInject.dispatchEvent("click");
  mpgFaultAfterInject = byId["mpg-fault-state-out"].textContent;
  mpgFaultClear.dispatchEvent("click");
  mpgFaultAfterClear = byId["mpg-fault-state-out"].textContent;
  mpgFaultBadReset.dispatchEvent("click");
  mpgFaultAfterBadReset = byId["mpg-fault-state-out"].textContent;
  mpgFaultReset.dispatchEvent("click");
  mpgFaultAfterGoodReset = byId["mpg-fault-state-out"].textContent;
  mpgFaultLogFinal = byId["mpg-fault-log"].textContent;
}
const mpgDwgCaptions = [];
for (let d = 0; d < 18; d++) {
  const db = byId["mpg-dwg-btn-" + d];
  if (db) {
    db.dispatchEvent("click");
    mpgDwgCaptions.push(byId["mpg-dwg-caption"] ? byId["mpg-dwg-caption"].textContent : "");
  }
}
const mpgIsoBeamSel = byId["mpg-iso-beam-res"];
const mpgIsoApronSlider = byId["mpg-iso-apron"];
let mpgIsoDefaultOut = byId["mpg-iso-preview-out"] ? byId["mpg-iso-preview-out"].textContent : "";
let mpgIsoCoarseOut = "";
if (mpgIsoBeamSel && mpgIsoApronSlider) {
  mpgIsoBeamSel.value = "70";
  mpgIsoBeamSel.dispatchEvent("change");
  mpgIsoCoarseOut = byId["mpg-iso-preview-out"] ? byId["mpg-iso-preview-out"].textContent : "";
  mpgIsoBeamSel.value = "30";
  mpgIsoBeamSel.dispatchEvent("change");
}
const mpgDegScSel = byId["mpg-deg-scenario"];
const mpgDegModeSel = byId["mpg-deg-mode"];
const mpgDegBaySel = byId["mpg-deg-bay"];
let mpgDegDefaultOut = byId["mpg-deg-preview-out"] ? byId["mpg-deg-preview-out"].textContent : "";
let mpgDegTowerWorstOut = "";
if (mpgDegScSel && mpgDegModeSel && mpgDegBaySel) {
  mpgDegScSel.value = "tower4L2B";
  mpgDegScSel.dispatchEvent("change");
  mpgDegModeSel.value = "COMBINED_BAY_IMMOBILIZED";
  mpgDegModeSel.dispatchEvent("change");
  mpgDegBaySel.value = "0";
  mpgDegBaySel.dispatchEvent("change");
  mpgDegTowerWorstOut = byId["mpg-deg-preview-out"] ? byId["mpg-deg-preview-out"].textContent : "";
}
// Exercise Wave 16 Section 7-9 interactive widgets (Drawer-Jam/Chock, FTA Cut Sets, ACI 318 Foundation).
const mpgJamHSlider = byId["mpg-jam-hshoe"];
const mpgJamMuSlider = byId["mpg-jam-mu"];
const mpgChockHSlider = byId["mpg-chock-h"];
let mpgJamDefaultOut = byId["mpg-jam-preview-out"] ? byId["mpg-jam-preview-out"].textContent : "";
let mpgJamFailOut = "";
let mpgJamHValuetext = mpgJamHSlider ? mpgJamHSlider.getAttribute("aria-valuetext") : "";
if (mpgJamHSlider && mpgJamMuSlider && mpgChockHSlider) {
  mpgJamHSlider.value = "0.30";
  mpgJamHSlider.dispatchEvent("input");
  mpgChockHSlider.value = "50";
  mpgChockHSlider.dispatchEvent("input");
  mpgJamFailOut = byId["mpg-jam-preview-out"] ? byId["mpg-jam-preview-out"].textContent : "";
  mpgJamHValuetext = mpgJamHSlider.getAttribute("aria-valuetext") || "";
  mpgJamHSlider.value = "0.90";
  mpgJamHSlider.dispatchEvent("input");
  mpgChockHSlider.value = "90";
  mpgChockHSlider.dispatchEvent("input");
}
const mpgFtaSel = byId["mpg-fta-te"];
let mpgFtaDefaultOut = byId["mpg-fta-preview-out"] ? byId["mpg-fta-preview-out"].textContent : "";
let mpgFtaTe4Out = "";
if (mpgFtaSel) {
  mpgFtaSel.value = "TE-4";
  mpgFtaSel.dispatchEvent("change");
  mpgFtaTe4Out = byId["mpg-fta-preview-out"] ? byId["mpg-fta-preview-out"].textContent : "";
  mpgFtaSel.value = "TE-1";
  mpgFtaSel.dispatchEvent("change");
}
const mpgFndCaseSel = byId["mpg-fnd-case"];
const mpgFndSlabSel = byId["mpg-fnd-slab"];
const mpgFndLocSel = byId["mpg-fnd-loc"];
let mpgFndDefaultOut = byId["mpg-fnd-preview-out"] ? byId["mpg-fnd-preview-out"].textContent : "";
let mpgFndUnbracedFailOut = "";
let mpgFndThinEdgeFailOut = "";
if (mpgFndCaseSel && mpgFndSlabSel && mpgFndLocSel) {
  mpgFndCaseSel.value = "fourLevelTowerUnbracedSway";
  mpgFndCaseSel.dispatchEvent("change");
  mpgFndUnbracedFailOut = byId["mpg-fnd-preview-out"] ? byId["mpg-fnd-preview-out"].textContent : "";
  mpgFndCaseSel.value = "fourLevelTowerBraced";
  mpgFndCaseSel.dispatchEvent("change");
  mpgFndSlabSel.value = "100";
  mpgFndSlabSel.dispatchEvent("change");
  mpgFndLocSel.value = "edge";
  mpgFndLocSel.dispatchEvent("change");
  mpgFndThinEdgeFailOut = byId["mpg-fnd-preview-out"] ? byId["mpg-fnd-preview-out"].textContent : "";
  mpgFndSlabSel.value = "200";
  mpgFndSlabSel.dispatchEvent("change");
  mpgFndLocSel.value = "interior";
  mpgFndLocSel.dispatchEvent("change");
}

// Exercise Wave 19 Section 10-11 interactive widgets (All-Season Climate/Grease, Modal/Fatigue & Elastoplastic Arrest).
const mpgClimTempSlider = byId["mpg-clim-temp"];
const mpgClimFluidSel = byId["mpg-clim-fluid"];
const mpgClimGreaseSel = byId["mpg-clim-grease"];
let mpgClimDefaultOut = byId["mpg-clim-preview-out"] ? byId["mpg-clim-preview-out"].textContent : "";
let mpgClimColdPtfeOut = "";
let mpgClimHot45Out = "";
let mpgClimTempValuetext = mpgClimTempSlider ? mpgClimTempSlider.getAttribute("aria-valuetext") : "";
if (mpgClimTempSlider && mpgClimFluidSel && mpgClimGreaseSel) {
  mpgClimTempSlider.value = "-20";
  mpgClimTempSlider.dispatchEvent("input");
  mpgClimFluidSel.value = "SYNTHETIC_HVLP_ISO_VG_32";
  mpgClimFluidSel.dispatchEvent("change");
  mpgClimGreaseSel.value = "DRY_PTFE_PAO";
  mpgClimGreaseSel.dispatchEvent("change");
  mpgClimColdPtfeOut = byId["mpg-clim-preview-out"] ? byId["mpg-clim-preview-out"].textContent : "";
  mpgClimTempValuetext = mpgClimTempSlider.getAttribute("aria-valuetext") || "";
  mpgClimTempSlider.value = "45";
  mpgClimTempSlider.dispatchEvent("input");
  mpgClimHot45Out = byId["mpg-clim-preview-out"] ? byId["mpg-clim-preview-out"].textContent : "";
  mpgClimTempSlider.value = "-10";
  mpgClimTempSlider.dispatchEvent("input");
  mpgClimFluidSel.value = "MINERAL_ISO_VG_46";
  mpgClimFluidSel.dispatchEvent("change");
  mpgClimGreaseSel.value = "NLGI2_MINERAL";
  mpgClimGreaseSel.dispatchEvent("change");
}

const mpgDynFrameSel = byId["mpg-dyn-frame"];
const mpgDynImpSel = byId["mpg-dyn-impact"];
let mpgDynDefaultOut = byId["mpg-dyn-preview-out"] ? byId["mpg-dyn-preview-out"].textContent : "";
let mpgDynSevereOut = "";
if (mpgDynFrameSel && mpgDynImpSel) {
  mpgDynFrameSel.value = "fourLevelTowerUnbracedSway";
  mpgDynFrameSel.dispatchEvent("change");
  mpgDynImpSel.value = "SEVERE_DEGRADED_1PAWL_50MM";
  mpgDynImpSel.dispatchEvent("change");
  mpgDynSevereOut = byId["mpg-dyn-preview-out"] ? byId["mpg-dyn-preview-out"].textContent : "";
  mpgDynFrameSel.value = "twoLevelBraced";
  mpgDynFrameSel.dispatchEvent("change");
  mpgDynImpSel.value = "NOMINAL_2PAWL_15MM";
  mpgDynImpSel.dispatchEvent("change");
}

// Exercise Wave 22 Section 12-13 interactive widgets (Water-Hammer / Acoustics & 3D C-Box Space Frame).
const mpgHaCaseSel = byId["mpg-ha-case"];
const mpgHaAcSel = byId["mpg-ha-acoustic"];
const mpgHaDistSlider = byId["mpg-ha-dist"];
let mpgHaDefaultOut = byId["mpg-ha-preview-out"] ? byId["mpg-ha-preview-out"].textContent : "";
let mpgHaSoftOpenFailOut = "";
let mpgHaDistValuetext = mpgHaDistSlider ? mpgHaDistSlider.getAttribute("aria-valuetext") : "";
if (mpgHaCaseSel && mpgHaAcSel && mpgHaDistSlider) {
  mpgHaCaseSel.value = "SOFT_CLOSE_150MS_AIR_0PCT";
  mpgHaCaseSel.dispatchEvent("change");
  mpgHaAcSel.value = "OPEN_RIGID_MOUNT";
  mpgHaAcSel.dispatchEvent("change");
  mpgHaDistSlider.value = "15";
  mpgHaDistSlider.dispatchEvent("input");
  mpgHaSoftOpenFailOut = byId["mpg-ha-preview-out"] ? byId["mpg-ha-preview-out"].textContent : "";
  mpgHaDistValuetext = mpgHaDistSlider.getAttribute("aria-valuetext") || "";
  mpgHaCaseSel.value = "ESTOP_SLAM_SHUT_15MS_AIR_0PCT";
  mpgHaCaseSel.dispatchEvent("change");
  mpgHaAcSel.value = "ISOLATORS_PLUS_50MM_HPU_SHROUD";
  mpgHaAcSel.dispatchEvent("change");
  mpgHaDistSlider.value = "7.5";
  mpgHaDistSlider.dispatchEvent("input");
}

const mpgSfHeightSel = byId["mpg-sf-height"];
const mpgSfTopoSel = byId["mpg-sf-topo"];
let mpgSfDefaultOut = byId["mpg-sf-preview-out"] ? byId["mpg-sf-preview-out"].textContent : "";
let mpgSfRearFailOut = "";
if (mpgSfHeightSel && mpgSfTopoSel) {
  mpgSfTopoSel.value = "REAR_ONLY_OPEN_ROOF";
  mpgSfTopoSel.dispatchEvent("change");
  mpgSfRearFailOut = byId["mpg-sf-preview-out"] ? byId["mpg-sf-preview-out"].textContent : "";
  mpgSfTopoSel.value = "C_BOX_REAR_ROOF_AND_OUTER_SIDES";
  mpgSfTopoSel.dispatchEvent("change");
}

// Exercise Wave 25 Section 14-15 interactive widgets (Dispatch/Queue/Cooler & Fire/Corrosion/Carbon).
const mpgDqRateSel = byId["mpg-dq-rate"];
const mpgDqApronSel = byId["mpg-dq-apron"];
const mpgDqPolSel = byId["mpg-dq-policy"];
const mpgDqOutEl = byId["mpg-dq-preview-out"];
let mpgDqDefaultOut = mpgDqOutEl ? mpgDqOutEl.textContent : "";
let mpgDqCongestedFailOut = "";
let mpgDqOutRole = mpgDqOutEl ? mpgDqOutEl.getAttribute("role") : "";
if (mpgDqRateSel && mpgDqApronSel && mpgDqPolSel) {
  mpgDqRateSel.value = "5";
  mpgDqRateSel.dispatchEvent("change");
  mpgDqApronSel.value = "1";
  mpgDqApronSel.dispatchEvent("change");
  mpgDqPolSel.value = "0";
  mpgDqPolSel.dispatchEvent("change");
  mpgDqCongestedFailOut = mpgDqOutEl ? mpgDqOutEl.textContent : "";
  mpgDqRateSel.value = "3";
  mpgDqRateSel.dispatchEvent("change");
  mpgDqApronSel.value = "3";
  mpgDqApronSel.dispatchEvent("change");
  mpgDqPolSel.value = "3";
  mpgDqPolSel.dispatchEvent("change");
}

const mpgFccMemSel = byId["mpg-fcc-member"];
const mpgFccFireSel = byId["mpg-fcc-fire"];
const mpgFccProtSel = byId["mpg-fcc-prot"];
const mpgFccCorrSel = byId["mpg-fcc-corr"];
const mpgFccOutEl = byId["mpg-fcc-preview-out"];
let mpgFccDefaultOut = mpgFccOutEl ? mpgFccOutEl.textContent : "";
let mpgFccBarePalletFailOut = "";
let mpgFccOutAriaLive = mpgFccOutEl ? mpgFccOutEl.getAttribute("aria-live") : "";
if (mpgFccMemSel && mpgFccFireSel && mpgFccProtSel && mpgFccCorrSel) {
  mpgFccMemSel.value = "PALLET_DECK_STRINGER";
  mpgFccMemSel.dispatchEvent("change");
  mpgFccProtSel.value = "BARE_UNPROTECTED";
  mpgFccProtSel.dispatchEvent("change");
  mpgFccCorrSel.value = "C5|BOF";
  mpgFccCorrSel.dispatchEvent("change");
  mpgFccBarePalletFailOut = mpgFccOutEl ? mpgFccOutEl.textContent : "";
  mpgFccMemSel.value = "COLUMN_4L_HSS220";
  mpgFccMemSel.dispatchEvent("change");
  mpgFccProtSel.value = "CALCIUM_SILICATE_25MM";
  mpgFccProtSel.dispatchEvent("change");
  mpgFccCorrSel.value = "C5|EAF";
  mpgFccCorrSel.dispatchEvent("change");
}

// Exercise Wave 28 Section 16-17 interactive widgets (Vehicle Ergonomics/Ramp/Chock & Blackout/LFP/PV/EVSE).
const mpgVeVehSel = byId["mpg-ve-vehicle"];
const mpgVePortalSel = byId["mpg-ve-portal"];
const mpgVeRampSel = byId["mpg-ve-ramp"];
const mpgVeSpeedSel = byId["mpg-ve-speed"];
const mpgVeOutEl = byId["mpg-ve-preview-out"];
let mpgVeDefaultOut = mpgVeOutEl ? mpgVeOutEl.textContent : "";
let mpgVeEvStubFailOut = "";
let mpgVeMitigatedPassOut = "";
let mpgVeOutRole = mpgVeOutEl ? mpgVeOutEl.getAttribute("role") : "";
let mpgVeOutAriaLive = mpgVeOutEl ? mpgVeOutEl.getAttribute("aria-live") : "";
if (mpgVeVehSel && mpgVePortalSel && mpgVeRampSel && mpgVeSpeedSel) {
  mpgVeVehSel.value = "LOW_FLOOR_EV_SEDAN";
  mpgVeVehSel.dispatchEvent("change");
  mpgVeRampSel.value = "STUB_RAMP_0p60M";
  mpgVeRampSel.dispatchEvent("change");
  mpgVeSpeedSel.value = "1.2";
  mpgVeSpeedSel.dispatchEvent("change");
  mpgVeEvStubFailOut = mpgVeOutEl ? mpgVeOutEl.textContent : "";
  mpgVePortalSel.value = "MITIGATED_2800_REAR_CYL_FIRECLAD";
  mpgVePortalSel.dispatchEvent("change");
  mpgVeRampSel.value = "DUAL_TRANSITION_RAMP_2p00M";
  mpgVeRampSel.dispatchEvent("change");
  mpgVeMitigatedPassOut = mpgVeOutEl ? mpgVeOutEl.textContent : "";
  mpgVeVehSel.value = "MAX_ENVELOPE_SUV";
  mpgVeVehSel.dispatchEvent("change");
  mpgVePortalSel.value = "BASELINE_2600_BARE_2L_FRONT_CYL";
  mpgVePortalSel.dispatchEvent("change");
  mpgVeRampSel.value = "STANDARD_RAMP_1p50M";
  mpgVeRampSel.dispatchEvent("change");
  mpgVeSpeedSel.value = "4.0";
  mpgVeSpeedSel.dispatchEvent("change");
}

const mpgPbeCfgSel = byId["mpg-pbe-config"];
const mpgPbeBkSel = byId["mpg-pbe-backup"];
const mpgPbeFeedSel = byId["mpg-pbe-feeder"];
const mpgPbeClimSel = byId["mpg-pbe-climate"];
const mpgPbeEvseSel = byId["mpg-pbe-evse"];
const mpgPbeOutEl = byId["mpg-pbe-preview-out"];
let mpgPbeDefaultOut = mpgPbeOutEl ? mpgPbeOutEl.textContent : "";
let mpgPbeManualDolOverloadOut = "";
let mpgPbeOutRole = mpgPbeOutEl ? mpgPbeOutEl.getAttribute("role") : "";
let mpgPbeOutAriaLive = mpgPbeOutEl ? mpgPbeOutEl.getAttribute("aria-live") : "";
if (mpgPbeCfgSel && mpgPbeBkSel && mpgPbeFeedSel && mpgPbeClimSel && mpgPbeEvseSel) {
  mpgPbeCfgSel.value = "FOUR_LEVEL_2B_ALL_CHAIN";
  mpgPbeCfgSel.dispatchEvent("change");
  mpgPbeBkSel.value = "MANUAL_GRAVITY_BYPASS_ONLY";
  mpgPbeBkSel.dispatchEvent("change");
  mpgPbeFeedSel.value = "RESIDENTIAL_230V_1PH_DOL";
  mpgPbeFeedSel.dispatchEvent("change");
  mpgPbeClimSel.value = "LOW_SOLAR_3p0_PSH";
  mpgPbeClimSel.dispatchEvent("change");
  mpgPbeEvseSel.value = "UNMANAGED_5X7p2KW_ON_400V_32A";
  mpgPbeEvseSel.dispatchEvent("change");
  mpgPbeManualDolOverloadOut = mpgPbeOutEl ? mpgPbeOutEl.textContent : "";
  mpgPbeCfgSel.value = "TWO_LEVEL_3B_HYDRAULIC";
  mpgPbeCfgSel.dispatchEvent("change");
  mpgPbeBkSel.value = "SHARED_OCE_CTL01_LFP_30KWH_BESS";
  mpgPbeBkSel.dispatchEvent("change");
  mpgPbeFeedSel.value = "RESIDENTIAL_230V_1PH_16A_WITH_LFP_BESS";
  mpgPbeFeedSel.dispatchEvent("change");
  mpgPbeClimSel.value = "TEMPERATE_4p5_PSH";
  mpgPbeClimSel.dispatchEvent("change");
  mpgPbeEvseSel.value = "DYNAMIC_IEC61851_ON_400V_32A";
  mpgPbeEvseSel.dispatchEvent("change");
}

const mpgIv2ScSel = byId["mpg-iv2-scenario"];
const mpgIv2StepSlider = byId["mpg-iv2-step"];
const mpgIv2StepOutEl = byId["mpg-iv2-step-out"];
const mpgIv2OutEl = byId["mpg-iv2-preview-out"];
let mpgIv2DefaultOut = mpgIv2OutEl ? mpgIv2OutEl.textContent : "";
let mpgIv2TripFinalOut = "";
let mpgIv2TripStep0Out = "";
let mpgIv2TripFinalStepOut = "";
let mpgIv2Step0Valuetext = "";
let mpgIv2OutRole = mpgIv2OutEl ? mpgIv2OutEl.getAttribute("role") : "";
let mpgIv2OutAriaLive = mpgIv2OutEl ? mpgIv2OutEl.getAttribute("aria-live") : "";
if (mpgIv2ScSel && mpgIv2StepSlider && mpgIv2OutEl) {
  mpgIv2ScSel.value = "ESTOP_CHANNEL_B_STUCK";
  mpgIv2ScSel.dispatchEvent("change");
  mpgIv2TripFinalOut = mpgIv2OutEl.textContent;
  mpgIv2TripFinalStepOut = mpgIv2StepOutEl ? mpgIv2StepOutEl.textContent : "";
  mpgIv2StepSlider.value = "0";
  mpgIv2StepSlider.dispatchEvent("input");
  mpgIv2TripStep0Out = mpgIv2OutEl.textContent;
  mpgIv2Step0Valuetext = mpgIv2StepSlider.getAttribute("aria-valuetext") || "";
  mpgIv2ScSel.value = "NOMINAL_2L3B_RETRIEVAL";
  mpgIv2ScSel.dispatchEvent("change");
}

// Verify all 7 SVG charts (4 original + 3 MPG-01 Puzzle/Thermal/Detail) and Economics Y-axis non-overlap geometry using stable IDs.
const svgs = allElements.filter((e) => e.tagName === "svg" && e !== svgChild);
const econSvg = byId["oce-economics-svg"];
const yAxisLine = econSvg.children.find((c) => c.tagName === "line" && c.getAttribute("x1") === c.getAttribute("x2"));
const yAxisLabels = econSvg.children.filter((c) => c.tagName === "text" && Number(c.getAttribute("x")) < Number(yAxisLine.getAttribute("x1")));

// Exercise all 11 sliders (5 existing + 6 AN-MPG-001A) plus 5-way lift architecture selector & rod clamp.
const sliderIds = [
  "sl-lc001-payload", "sl-lc002-speed", "sl-lc002-decel", "sl-elc-power", "sl-econ-hours",
  "sl-mpg-mass", "sl-mpg-speed", "sl-mpg-bore", "sl-mpg-rod", "sl-mpg-mu", "sl-mpg-cycles"
];
const baselineOutputs = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).map((e) => e.textContent);
const mpgArchSel = byId["sl-mpg-arch"];
let mpgScrewOutput = "";
let mpgRodClampedVal = "";
if (mpgArchSel) {
  mpgArchSel.value = "screw_jack";
  mpgArchSel.dispatchEvent("change");
  mpgScrewOutput = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).slice(-1)[0].textContent;
}
if (byId["sl-mpg-bore"] && byId["sl-mpg-rod"]) {
  byId["sl-mpg-bore"].value = "60";
  byId["sl-mpg-bore"].dispatchEvent("input");
  byId["sl-mpg-rod"].value = "90";
  byId["sl-mpg-rod"].dispatchEvent("input");
  mpgRodClampedVal = String(byId["sl-mpg-rod"].value);
}
for (const id of sliderIds) {
  const s = byId[id];
  if (!s) throw new Error("missing slider " + id);
  s.value = s.getAttribute("min");
  s.dispatchEvent("input");
  s.value = s.getAttribute("max");
  s.dispatchEvent("input");
}
const maxOutputs = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).map((e) => e.textContent);
const resetBtn = allElements.find((e) => e.tagName === "button" && e.textContent.includes("Reset all sliders"));
resetBtn.dispatchEvent("click");
const liveAfterReset = byId["preview-live"].textContent;
const resetOutputs = allElements.filter((e) => e.tagName === "p" && e.textContent.startsWith("[CLIENT_PREVIEW_UNREVIEWED]")).map((e) => e.textContent);

// Verify Equipment & Parts DB BOM/assembly drilldown switches cleanly to OCE-CTL-01 and OCE-MPG-01 Chain Hoist variant.
const drillSel = byId["cat-drilldown-eq"];
const drillAppSel = byId["cat-drilldown-app"];
let drillText = "";
let drillMpgChainText = "";
if (drillSel) {
  drillSel.value = "OCE-CTL-01";
  drillSel.dispatchEvent("change");
  drillText = byId["cat-drilldown-panel"] ? byId["cat-drilldown-panel"].textContent : "";
  if (drillAppSel) {
    drillSel.value = "OCE-MPG-01";
    drillSel.dispatchEvent("change");
    drillAppSel.value = "APP-MPG-ALL-CHAIN-2L3B";
    drillAppSel.dispatchEvent("change");
    drillMpgChainText = byId["cat-drilldown-panel"] ? byId["cat-drilldown-panel"].textContent : "";
  }
}

byId["sl-lc001-payload"].value = "500";
byId["sl-lc001-payload"].dispatchEvent("input");
const liveAfterSliderMove = byId["preview-live"].textContent;

process.stdout.write(JSON.stringify({
  renderMode,
  panelLengths: Object.fromEntries(Object.entries(panelTexts).map(([k, v]) => [k, v.length])),
  anyBadTokens: Object.values(panelTexts).some((t) => /\b(NaN|undefined|Infinity)\b/.test(t)),
  afterRight,
  afterEnd,
  afterWrapLeft,
  svgCount: svgs.length,
  svgIds: svgs.map((s) => s.id),
  svgNamespaces: svgs.map((s) => s.namespaceURI),
  econYAxisX: Number(yAxisLine.getAttribute("x1")),
  econYLabels: yAxisLabels.map((l) => ({ x: Number(l.getAttribute("x")), anchor: l.getAttribute("text-anchor"), text: l.textContent })),
  baselineOutputs,
  maxOutputs,
  resetOutputs,
  liveAfterReset,
  liveAfterSliderMove,
  showroomInspectorText,
  catalogPanelText: panelTexts["panel-catalog"],
  mpgSimPanelText: panelTexts["panel-mpg-sim"],
  acmsPanelText: panelTexts["panel-acms"],
  mpgDiningAfterNext,
  mpgDiningAfterReset,
  mpgTowerStepText,
  mpgFaultAfterInject,
  mpgFaultAfterClear,
  mpgFaultAfterBadReset,
  mpgFaultAfterGoodReset,
  mpgFaultLogFinal,
  mpgDwgCaptions,
  mpgIsoDefaultOut,
  mpgIsoCoarseOut,
  mpgDegDefaultOut,
  mpgDegTowerWorstOut,
  mpgJamDefaultOut,
  mpgJamFailOut,
  mpgJamHValuetext,
  mpgFtaDefaultOut,
  mpgFtaTe4Out,
  mpgFndDefaultOut,
  mpgFndUnbracedFailOut,
  mpgFndThinEdgeFailOut,
  mpgClimDefaultOut,
  mpgClimColdPtfeOut,
  mpgClimHot45Out,
  mpgClimTempValuetext,
  mpgDynDefaultOut,
  mpgDynSevereOut,
  mpgHaDefaultOut,
  mpgHaSoftOpenFailOut,
  mpgHaDistValuetext,
  mpgSfDefaultOut,
  mpgSfRearFailOut,
  mpgDqDefaultOut,
  mpgDqCongestedFailOut,
  mpgDqOutRole,
  mpgFccDefaultOut,
  mpgFccBarePalletFailOut,
  mpgFccOutAriaLive,
  mpgVeDefaultOut,
  mpgVeEvStubFailOut,
  mpgVeMitigatedPassOut,
  mpgVeOutRole,
  mpgVeOutAriaLive,
  mpgPbeDefaultOut,
  mpgPbeManualDolOverloadOut,
  mpgPbeOutRole,
  mpgPbeOutAriaLive,
  mpgIv2DefaultOut,
  mpgIv2TripFinalOut,
  mpgIv2TripStep0Out,
  mpgIv2TripFinalStepOut,
  mpgIv2Step0Valuetext,
  mpgIv2OutRole,
  mpgIv2OutAriaLive,
  drillText,
  drillMpgChainText,
  kitResultsText,
  kitBomRowCount,
  kitExtraAddedText,
  kitRenderedNames,
  kitVariantOptionLabels,
  inspectorTableDataLabels,
  kitCostKpiValue,
  kitCostUnitTexts,
  mpgScrewOutput,
  mpgRodClampedVal,
  wirePressed: wfBtn ? wfBtn.getAttribute("aria-pressed") : null,
  clearancePressed: clBtn ? clBtn.getAttribute("aria-pressed") : null,
  vehPressedInit,
  vehPressedAfterToggle,
  dimPressedInit,
  dimPressedAfterToggle,
  linesBeforeWire,
  linesAfterWire,
  linesAfterClearance,
  compObjText,
  roverObjText,
  glStats: {
    shadersCompiled: glStats.shadersCompiled,
    programsLinked: glStats.programsLinked,
    drawCalls: glStats.drawCalls,
    trianglesDrawn: glStats.trianglesDrawn,
    linesDrawn: glStats.linesDrawn,
    bufferUploads: glStats.bufferUploads,
  },
  ctx2dStats,
  rafBeforeTabSwitch,
  rafAfterTabSwitch,
  cancelRafCount,
  downloadedFiles: Object.fromEntries(Object.entries(downloaded).map(([k, v]) => [k, v.slice(0, 200)])),
  downloadedLengths: Object.fromEntries(Object.entries(downloaded).map(([k, v]) => [k, v.length])),
  downloadedStlText: Object.entries(downloaded).find(([k]) => k.endsWith(".stl"))?.[1] || "",
  downloadedGltfText: indivGltfText,
  collectiveGltfText,
  collectiveDimCountDesktop,
  collectiveDimCountNarrow,
  collectiveDimCountMobile,
  hudAuditDesktop,
  hudAuditNarrow,
  hudAuditMobile,
}));
"""
        with tempfile.TemporaryDirectory(prefix="oce-dom-harness-") as temp_dir:
            payload_path = Path(temp_dir) / "payload.json"
            harness_path = Path(temp_dir) / "harness.js"
            payload_path.write_text(
                json.dumps({"jsonText": data_match.group(1), "jsText": js_match.group(1), "tabSpecs": tab_specs}),
                encoding="utf-8",
            )
            harness_path.write_text(harness, encoding="utf-8")

            # Run BOTH native WebGL2 backend AND automatic 2D-canvas fallback end-to-end!
            results_by_mode = {}
            for mode in ("webgl2", "2d-fallback"):
                proc = subprocess.run(
                    ["node", str(harness_path), str(payload_path), mode],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, f"[{mode}] {proc.stderr}")
                results_by_mode[mode] = json.loads(proc.stdout)

        result = results_by_mode["webgl2"]
        fallback = results_by_mode["2d-fallback"]

        # Verify WebGL2 backend compiled shaders, linked program, executed Wireframe & Clearance toggles, and drew without NaN uniforms.
        self.assertGreaterEqual(result["glStats"]["shadersCompiled"], 2)
        self.assertGreaterEqual(result["glStats"]["programsLinked"], 1)
        self.assertGreater(result["glStats"]["drawCalls"], 20)
        self.assertGreater(result["glStats"]["trianglesDrawn"], 500)
        self.assertGreater(result["glStats"]["linesDrawn"], 0)
        self.assertEqual(result["wirePressed"], "true")
        self.assertEqual(result["clearancePressed"], "true")
        self.assertEqual(result["vehPressedInit"], "true")
        self.assertEqual(result["vehPressedAfterToggle"], "false")
        self.assertEqual(result["dimPressedInit"], "false")
        self.assertEqual(result["dimPressedAfterToggle"], "true")
        self.assertGreater(result["linesAfterWire"], result["linesBeforeWire"])
        self.assertGreater(result["linesAfterClearance"], result["linesAfterWire"])
        self.assertGreater(result["ctx2dStats"]["hudTextCalls"], 0)

        # Verify horizontal cylinder orientation in JS matches Python (no double-swap clipping below z=0 or floating wheels!).
        def _obj_z_bounds(obj_txt: str) -> tuple[float, float]:
            zs = [float(line.split()[3]) for line in obj_txt.splitlines() if line.startswith("v ")]
            return min(zs), max(zs)

        comp_z0, comp_z1 = _obj_z_bounds(result["compObjText"])
        self.assertAlmostEqual(comp_z0, 0.0, places=3)
        self.assertAlmostEqual(comp_z1, 1.34, places=2)
        rover_z0, rover_z1 = _obj_z_bounds(result["roverObjText"])
        self.assertAlmostEqual(rover_z0, 0.0, places=3)
        self.assertAlmostEqual(rover_z1, 1.44, places=2)

        # Verify automatic 2D-canvas fallback rendered polygons cleanly when WebGL is unavailable.
        self.assertEqual(fallback["glStats"]["drawCalls"], 0)
        self.assertGreater(fallback["ctx2dStats"]["fillCalls"], 50)
        self.assertGreater(fallback["ctx2dStats"]["fillTextCalls"], 0)

        # Verify requestAnimationFrame teardown on tab switch (zero rAF leak!).
        self.assertEqual(result["rafBeforeTabSwitch"], 1)
        self.assertEqual(result["rafAfterTabSwitch"], 0)
        self.assertGreaterEqual(result["cancelRafCount"], 1)

        # Verify in-browser OBJ, car-free mm STL, multi-material linear-PBR glTF 2.0, and OpenSCAD downloads.
        dl_files = result["downloadedFiles"]
        self.assertGreaterEqual(len(dl_files), 4, f"expected >=4 downloaded files, got {list(dl_files)}")
        self.assertTrue(any(k.endswith(".obj") and "v " in v for k, v in dl_files.items()))
        self.assertTrue(result["downloadedStlText"].startswith("solid oce_showroom_concept_only_mm"))
        # Verify millimetre coordinates in client STL (tower height is ~9200 mm, well above 1000).
        stl_zs = [
            float(line.split()[3])
            for line in result["downloadedStlText"].splitlines()
            if line.strip().startswith("vertex ")
        ]
        self.assertGreater(max(stl_zs), 5000.0)
        self.assertTrue(any(k.endswith(".scad") and "CONCEPT ONLY" in v for k, v in dl_files.items()))
        gltf_doc = json.loads(result["downloadedGltfText"])
        self.assertEqual(gltf_doc["asset"]["version"], "2.0")
        self.assertGreaterEqual(len(gltf_doc["meshes"]), 2)
        self.assertGreaterEqual(len(gltf_doc["materials"]), 2)
        self.assertIn("NORMAL", gltf_doc["meshes"][0]["primitives"][0]["attributes"])
        total_verts = sum(acc["count"] for acc in gltf_doc["accessors"] if acc.get("type") == "VEC3") // 2
        self.assertGreater(total_verts, 300)
        uri = gltf_doc["buffers"][0]["uri"]
        self.assertTrue(uri.startswith("data:application/octet-stream;base64,"))
        self.assertEqual(len(base64.b64decode(uri.split(",", 1)[1])), gltf_doc["buffers"][0]["byteLength"])

        # Verify bit-exact IEEE-754 float32 accessor min/max bounds on both individual and collective client glTF exports.
        for label, gltf_raw in (
            ("individual", result["downloadedGltfText"]),
            ("collective", result["collectiveGltfText"]),
        ):
            gdoc = json.loads(gltf_raw)
            buf = base64.b64decode(gdoc["buffers"][0]["uri"].split(",", 1)[1])
            checked_accs = 0
            for acc in gdoc["accessors"]:
                if "min" in acc and "max" in acc and acc.get("type") == "VEC3":
                    bv = gdoc["bufferViews"][acc["bufferView"]]
                    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
                    count = acc["count"]
                    vals = [struct.unpack_from("<fff", buf, off + i * 12) for i in range(count)]
                    exp_min = [min(v[c] for v in vals) for c in range(3)]
                    exp_max = [max(v[c] for v in vals) for c in range(3)]
                    self.assertEqual(acc["min"], exp_min, f"{label} glTF min mismatch")
                    self.assertEqual(acc["max"], exp_max, f"{label} glTF max mismatch")
                    checked_accs += 1
            self.assertGreater(checked_accs, 0, f"no bounded VEC3 accessors in {label} glTF")

        # Verify dimension callout density guard and zero HUD pill overlaps/header hits across desktop, narrow laptop, and mobile.
        for mode_label, mode_res in (("webgl2", result), ("2d-fallback", fallback)):
            self.assertEqual(mode_res["collectiveDimCountDesktop"], 27, mode_label)
            self.assertEqual(mode_res["collectiveDimCountNarrow"], 27, mode_label)
            self.assertEqual(mode_res["collectiveDimCountMobile"], 1, mode_label)
            for key, expected_pills in (
                ("hudAuditDesktop", 54),
                ("hudAuditNarrow", 54),
                ("hudAuditMobile", 28),
            ):
                audit = mode_res[key]
                self.assertEqual(audit["count"], expected_pills, f"{mode_label} {key}: {audit}")
                self.assertEqual(audit["overlaps"], 0, f"{mode_label} {key}: {audit}")
                self.assertEqual(audit["hdrHits"], 0, f"{mode_label} {key}: {audit}")
                self.assertEqual(audit["clipped"], 0, f"{mode_label} {key}: {audit}")

        # Verify Interactive Fleet/Kit Consolidation Planner updates live with untruncated BOM, second-variant row,
        # Peak Concurrent kW, Multi-Material Tonnage, Unified Tooling, and 3 engineering planners.
        self.assertIn("OCE-MPG-01", result["kitResultsText"])
        self.assertIn("OCE-CTL-01", result["kitResultsText"])
        self.assertIn("OCE-MPG-01:ALL-CHAIN-2L3B*1", result["kitExtraAddedText"])
        self.assertGreaterEqual(result["kitBomRowCount"], 15)
        self.assertIn("Shop Power (Peak / Conn.)", result["kitResultsText"])
        self.assertIn("Max Part Lead Time", result["kitResultsText"])
        self.assertIn("Fabrication Cut-List & Raw Stock Nesting Estimator", result["kitResultsText"])
        self.assertIn("Assembly Dependency DAG & Crew-Parallel Critical Path", result["kitResultsText"])
        self.assertIn("1 / 5 / 10-Year Preventive Wear-Part Replacement Schedule", result["kitResultsText"])
        self.assertIn("USD_SYNTHETIC_UNQUOTED", result["kitResultsText"])
        self.assertIn("USD_SYNTHETIC_UNQUOTED", result["kitCostKpiValue"])
        self.assertEqual(result["kitCostUnitTexts"], ["USD_SYNTHETIC_UNQUOTED"])
        self.assertIn("Consolidated Multi-Material Raw Tonnage", result["kitResultsText"])
        self.assertIn("Unified Shop Tooling Requirements", result["kitResultsText"])
        self.assertNotRegex(result["kitResultsText"], r"\b(NaN|undefined|Infinity)\b")

        # Verify EVERY equipment entry (all 19, including multi-variant concepts) in Kit Consolidation Planner renders its full untruncated name.
        bundle_doc = json.loads(data_match.group(1))
        expected_kit_names = [
            eq["name"]
            for eq in bundle_doc["equipment_catalog"]["equipment_summaries"]
        ]
        self.assertEqual(result["kitRenderedNames"], expected_kit_names)
        self.assertTrue(result["kitVariantOptionLabels"])
        self.assertFalse(any(lbl.startswith("APP-") for lbl in result["kitVariantOptionLabels"]))
        self.assertEqual(
            result["inspectorTableDataLabels"][:4],
            ["Footprint / H", "Cycle", "Drive Parts", "Cost"],
        )

        # Verify zero hardcoded drift in Catalog AN-MPG-001A table (180x9.5 mm, never 180x8.0 mm) and Preview OilHeat (63.0 kJ).
        self.assertIn("180x9.5 mm", result["catalogPanelText"])
        self.assertNotIn("180x8.0 mm", result["catalogPanelText"])
        mpg_baseline_out = result["baselineOutputs"][-1]
        self.assertIn("OilHeat=63.0 kJ", mpg_baseline_out)

        # All 11 panels populated and free of NaN/undefined/Infinity.
        self.assertEqual(len(result["panelLengths"]), 11)
        for panel_id, length in result["panelLengths"].items():
            self.assertGreater(length, 100, f"panel {panel_id} rendered too little text")
        self.assertFalse(result["anyBadTokens"])
        # Verify 11th tab MPG-01 Puzzle & Detail content, step controls, 7-fault interlock lifecycle, and DWG-MPG-01..03 switcher.
        self.assertIn("AN-MPG-002A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-003A", result["mpgSimPanelText"])
        self.assertIn("FMEA-MPG-01", result["mpgSimPanelText"])
        self.assertIn("FMEA-MPG-10", result["mpgSimPanelText"])
        self.assertIn("OPEN_UNASSESSED", result["mpgSimPanelText"])
        self.assertIn("LOCKS BEFORE DROP", result["mpgSimPanelText"])
        self.assertIn("t=0.0s", result["mpgDiningAfterReset"])
        self.assertIn("INITIAL_STATE", result["mpgDiningAfterReset"])
        self.assertNotEqual(result["mpgDiningAfterNext"], result["mpgDiningAfterReset"])
        self.assertIn("TREQ_01", result["mpgTowerStepText"])
        self.assertIn("FAULT_LATCHED", result["mpgFaultAfterInject"])
        self.assertIn("FAULT_LATCHED", result["mpgFaultAfterClear"])
        self.assertIn("FAULT_LATCHED", result["mpgFaultAfterBadReset"])
        self.assertIn("ARMED", result["mpgFaultAfterGoodReset"])
        self.assertIn("AUTO-RESTART BLOCKED", result["mpgFaultLogFinal"])
        self.assertIn("RESET_REQUIRES_ZERO", result["mpgFaultLogFinal"])
        self.assertIn("RESET_COMPLETE", result["mpgFaultLogFinal"])
        self.assertEqual(len(result["mpgDwgCaptions"]), 18)
        self.assertIn("DWG-MPG-01-drop-latch-pawl-detail.svg", result["mpgDwgCaptions"][0])
        self.assertIn("DWG-MPG-02-hydraulic-manifold-schematic.svg", result["mpgDwgCaptions"][1])
        self.assertIn("DWG-MPG-03-column-baseplate-and-4l2b-tower.svg", result["mpgDwgCaptions"][2])
        self.assertIn("DWG-MPG-04-proof-bench-and-chain-gauge.svg", result["mpgDwgCaptions"][3])
        self.assertIn("oce mpg-bench", result["mpgDwgCaptions"][3])
        self.assertIn("DWG-MPG-05-electrical-safety-chain-and-curtain-zone.svg", result["mpgDwgCaptions"][4])
        self.assertIn("oce mpg-electrical", result["mpgDwgCaptions"][4])
        self.assertIn("DWG-MPG-06-frame-moment-drift-and-degraded-recovery.svg", result["mpgDwgCaptions"][5])
        self.assertIn("oce mpg-frame", result["mpgDwgCaptions"][5])
        self.assertIn("DWG-MPG-07-pallet-grillage-lift-sync-and-guide-binding.svg", result["mpgDwgCaptions"][6])
        self.assertIn("oce mpg-lift-sync", result["mpgDwgCaptions"][6])
        self.assertIn("DWG-MPG-08-fault-tree-and-safety-traceability.svg", result["mpgDwgCaptions"][7])
        self.assertIn("oce mpg-safety-case", result["mpgDwgCaptions"][7])
        self.assertIn("DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg", result["mpgDwgCaptions"][8])
        self.assertIn("oce mpg-foundation", result["mpgDwgCaptions"][8])
        self.assertIn("DWG-MPG-10-erection-tolerance-climate-and-service-props.svg", result["mpgDwgCaptions"][9])
        self.assertIn("oce mpg-erection-climate", result["mpgDwgCaptions"][9])
        self.assertIn("DWG-MPG-11-modal-pdelta-fatigue-and-elastoplastic-impact.svg", result["mpgDwgCaptions"][10])
        self.assertIn("oce mpg-dynamics-fatigue", result["mpgDwgCaptions"][10])
        self.assertIn("DWG-MPG-12-hydraulic-transient-whip-and-acoustics.svg", result["mpgDwgCaptions"][11])
        self.assertIn("oce mpg-hydraulics-acoustics", result["mpgDwgCaptions"][11])
        self.assertIn("DWG-MPG-13-3d-space-frame-torsion-and-biaxial-aisc.svg", result["mpgDwgCaptions"][12])
        self.assertIn("oce mpg-space-frame", result["mpgDwgCaptions"][12])
        self.assertIn("DWG-MPG-14-queue-throughput-spillback-and-dispatch.svg", result["mpgDwgCaptions"][13])
        self.assertIn("oce mpg-dispatch-queue", result["mpgDwgCaptions"][13])
        self.assertIn("DWG-MPG-15-fire-resistance-corrosion-and-embodied-carbon.svg", result["mpgDwgCaptions"][14])
        self.assertIn("oce mpg-fire-corrosion-carbon", result["mpgDwgCaptions"][14])
        self.assertIn("DWG-MPG-16-vehicle-swept-path-ramp-egress-and-curb-impact.svg", result["mpgDwgCaptions"][15])
        self.assertIn("oce mpg-vehicle-ergonomics", result["mpgDwgCaptions"][15])
        self.assertIn("DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg", result["mpgDwgCaptions"][16])
        self.assertIn("oce mpg-power-blackout-ev", result["mpgDwgCaptions"][16])
        self.assertIn("DWG-MPG-18-interlock-v2-dual-channel-hil-and-model-check.svg", result["mpgDwgCaptions"][17])
        self.assertIn("oce mpg-interlock-v2", result["mpgDwgCaptions"][17])
        self.assertIn("AN-MPG-004A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-005A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-006A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-007A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-008A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-009A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-010A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-011A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-012A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-013A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-014A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-015A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-016A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-017A", result["mpgSimPanelText"])
        self.assertIn("AN-MPG-018A", result["mpgSimPanelText"])
        self.assertEqual(result["mpgVeOutRole"], "status")
        self.assertEqual(result["mpgVeOutAriaLive"], "polite")
        self.assertEqual(result["mpgPbeOutRole"], "status")
        self.assertEqual(result["mpgPbeOutAriaLive"], "polite")
        self.assertEqual(result["mpgIv2OutRole"], "status")
        self.assertEqual(result["mpgIv2OutAriaLive"], "polite")
        self.assertIn("NOMINAL_2L3B_RETRIEVAL", result["mpgIv2DefaultOut"])
        self.assertIn("state=ARMED", result["mpgIv2DefaultOut"])
        self.assertIn("CLIENT_PREVIEW_UNREVIEWED", result["mpgIv2DefaultOut"])
        self.assertIn("ESTOP_CHANNEL_B_STUCK", result["mpgIv2TripFinalOut"])
        self.assertIn("state=FAULT_LATCHED", result["mpgIv2TripFinalOut"])
        self.assertIn("SENSOR_DISCORDANCE", result["mpgIv2TripFinalOut"])
        self.assertIn("CLIENT_PREVIEW_UNREVIEWED", result["mpgIv2TripFinalOut"])
        self.assertIn("step 2 / 2", result["mpgIv2TripFinalStepOut"])
        self.assertIn("ESTOP_CHANNEL_B_STUCK", result["mpgIv2TripStep0Out"])
        self.assertIn("step 0/2", result["mpgIv2TripStep0Out"])
        self.assertIn("state=ARMED", result["mpgIv2TripStep0Out"])
        self.assertIn("CLIENT_PREVIEW_UNREVIEWED", result["mpgIv2TripStep0Out"])
        self.assertEqual(result["mpgIv2Step0Valuetext"], "step 0 of 2")
        self.assertIn("MAX_ENVELOPE_SUV", result["mpgVeDefaultOut"])
        self.assertIn("MIRROR PINCH", result["mpgVeDefaultOut"])
        self.assertIn("CLIMBS CHOCK", result["mpgVeDefaultOut"])
        self.assertIn("LOW_FLOOR_EV_SEDAN", result["mpgVeEvStubFailOut"])
        self.assertIn("EV BATTERY SCRAPE RISK", result["mpgVeEvStubFailOut"])
        self.assertIn("ARRESTED", result["mpgVeEvStubFailOut"])
        self.assertIn("MITIGATED_2800_REAR_CYL_FIRECLAD", result["mpgVeMitigatedPassOut"])
        self.assertIn("CLEAR", result["mpgVeMitigatedPassOut"])
        self.assertIn("PASS", result["mpgVeMitigatedPassOut"])
        self.assertIn("TWO_LEVEL_3B_HYDRAULIC", result["mpgPbeDefaultOut"])
        self.assertIn("5/5 rescued", result["mpgPbeDefaultOut"])
        self.assertIn("PASS <=5%", result["mpgPbeDefaultOut"])
        self.assertIn("FOUR_LEVEL_2B_ALL_CHAIN", result["mpgPbeManualDolOverloadOut"])
        self.assertIn("6 TRAPPED", result["mpgPbeManualDolOverloadOut"])
        self.assertIn("FAIL >5%", result["mpgPbeManualDolOverloadOut"])
        self.assertIn("OVERLOAD", result["mpgPbeManualDolOverloadOut"])
        self.assertEqual(result["mpgDqOutRole"], "status")
        self.assertEqual(result["mpgFccOutAriaLive"], "polite")
        self.assertIn("PASS 300s SLA", result["mpgDqDefaultOut"])
        self.assertIn("PASS <=5% street spillback", result["mpgDqDefaultOut"])
        self.assertIn("IDLE_PREPOSITION_PLUS_ACTIVE_25WK_COOLER", result["mpgDqDefaultOut"])
        self.assertIn("lockouts=0", result["mpgDqDefaultOut"])
        self.assertIn("FAIL 300s SLA", result["mpgDqCongestedFailOut"])
        self.assertIn("EXCEEDS 5% street spillback", result["mpgDqCongestedFailOut"])
        self.assertIn("FIFO_REACTIVE_PASSIVE_13p5WK", result["mpgDqCongestedFailOut"])
        self.assertIn("lockouts=14", result["mpgDqCongestedFailOut"])
        self.assertIn("COLUMN_4L_HSS220", result["mpgFccDefaultOut"])
        self.assertIn("PASS R60+", result["mpgFccDefaultOut"])
        self.assertIn("DUPLEX HDG+EPOXY REQ", result["mpgFccDefaultOut"])
        self.assertIn("EAF=2010 kg CO2e/stall", result["mpgFccDefaultOut"])
        self.assertIn("PALLET_DECK_STRINGER", result["mpgFccBarePalletFailOut"])
        self.assertIn("collapse @ 7.4 min", result["mpgFccBarePalletFailOut"])
        self.assertIn("FAIL R30", result["mpgFccBarePalletFailOut"])
        self.assertIn("BOF=4885 kg CO2e/stall", result["mpgFccBarePalletFailOut"])
        self.assertIn("relief cracks", result["mpgHaDefaultOut"])
        self.assertIn("PASS <=50 night", result["mpgHaDefaultOut"])
        self.assertIn("relief closed", result["mpgHaSoftOpenFailOut"])
        self.assertIn("FAIL >50 night", result["mpgHaSoftOpenFailOut"])
        self.assertEqual(result["mpgHaDistValuetext"], "15.0 m")
        self.assertIn("4L2B_C_BOX_REAR_ROOF_AND_OUTER_SIDES", result["mpgSfDefaultOut"])
        self.assertIn("PASS H/400", result["mpgSfDefaultOut"])
        self.assertIn("REAR CORNER ANCHOR UPLIFT = 36.32 kN", result["mpgSfDefaultOut"])
        self.assertIn("4L2B_REAR_ONLY_OPEN_ROOF", result["mpgSfRearFailOut"])
        self.assertIn("FAIL H/400", result["mpgSfRearFailOut"])
        self.assertIn("CAVITATION / VISC RISK", result["mpgClimDefaultOut"])
        self.assertIn("MISSES DROP WINDOW", result["mpgClimDefaultOut"])
        self.assertIn("LOCKS IN 43.08 ms", result["mpgClimColdPtfeOut"])
        self.assertEqual(result["mpgClimTempValuetext"], "-20 C")
        self.assertIn("PUMP STARTUP OK", result["mpgClimHot45Out"])
        self.assertIn("trips 65 C inhibit", result["mpgClimHot45Out"])
        self.assertIn("HPU ISOLATORS MANDATORY", result["mpgDynDefaultOut"])
        self.assertIn("ELASTIC ARREST: set=0.000 mm", result["mpgDynDefaultOut"])
        self.assertIn("4L unbraced Cat E' base weld FAILS 20-yr fatigue", result["mpgDynSevereOut"])
        self.assertIn("PLASTIC YIELD: set=8.023 mm", result["mpgDynSevereOut"])
        self.assertIn("NON-LOCKING OK", result["mpgJamDefaultOut"])
        self.assertIn("RETAINS SUV CRASH", result["mpgJamDefaultOut"])
        self.assertIn("SELF-LOCK JAM", result["mpgJamFailOut"])
        self.assertIn("FAILS SUV 1.5x CRASH", result["mpgJamFailOut"])
        self.assertEqual(result["mpgJamHValuetext"], "0.30 m")
        self.assertIn("TE-1", result["mpgFtaDefaultOut"])
        self.assertIn("0 single points", result["mpgFtaDefaultOut"])
        self.assertIn("TE-4", result["mpgFtaTe4Out"])
        self.assertIn("3 structural/manufacturing ORDER-1 single points", result["mpgFtaTe4Out"])
        self.assertIn("Punching DCR=0.186 (PASS", result["mpgFndDefaultOut"])
        self.assertIn("Eq.17.8.3 IR=3.260 (FAIL)", result["mpgFndUnbracedFailOut"])
        self.assertIn("Punching DCR=1.011 (FAIL", result["mpgFndThinEdgeFailOut"])
        self.assertIn("100 mm slab too thin", result["mpgFndThinEdgeFailOut"])
        self.assertIn("subassemblies.scad", result["mpgSimPanelText"])
        self.assertIn("manufacturing/mpg01", result["mpgSimPanelText"])
        self.assertIn("WITHIN SCREEN", result["mpgIsoDefaultOut"])
        self.assertIn("ARM_GT_40MM", result["mpgIsoCoarseOut"])
        self.assertIn("EXCEEDS APRON", result["mpgIsoCoarseOut"])
        self.assertIn("DEGRADED RECOVERY CLIENT_PREVIEW_UNREVIEWED:", result["mpgDegDefaultOut"])
        self.assertIn("VEH_104, VEH_105", result["mpgDegDefaultOut"])
        self.assertIn("1/7", result["mpgDegTowerWorstOut"])
        self.assertIn("PR-MPG-002", result["mpgDegTowerWorstOut"])
        self.assertIn("DOES NOT SERVE", result["acmsPanelText"])
        self.assertIn("0 / 12", result["acmsPanelText"])
        self.assertIn("17 classes", result["acmsPanelText"])
        self.assertIn("39 + 10", result["acmsPanelText"])
        self.assertIn("acms-supply-equipment.html", result["acmsPanelText"])
        self.assertIn("acms-v2-machines.html", result["acmsPanelText"])
        self.assertIn("ACMS-PRINTER-01", result["acmsPanelText"])
        self.assertIn("DI-APR-DEFLECTION-EXCEEDED", result["acmsPanelText"])
        self.assertIn("DI-ABT-BINGHAM-HOSE-EXCEEDED", result["acmsPanelText"])
        self.assertIn("ENG-C02", result["acmsPanelText"])
        self.assertIn("AN-BRK-001A", result["acmsPanelText"])
        self.assertIn("TBD (UNRELEASED)", result["acmsPanelText"])
        self.assertIn("OCE-MPG-01", result["showroomInspectorText"])
        self.assertIn("4-Level", result["showroomInspectorText"])

        # Keyboard navigation transitions.
        self.assertEqual([row[0] for row in result["afterRight"] if row[1] == "true"], ["tab-showroom"])
        self.assertEqual([row[0] for row in result["afterRight"] if row[2] is False], ["tab-showroom"])
        self.assertEqual([row[0] for row in result["afterEnd"] if row[1] == "true"], ["tab-acms"])
        self.assertEqual([row[0] for row in result["afterEnd"] if row[2] is False], ["tab-acms"])
        self.assertTrue(result["afterWrapLeft"])

        # All 7 SVG charts created in SVG namespace; Economics Y-axis labels right-aligned left of axis.
        self.assertEqual(result["svgCount"], 7)
        self.assertEqual(
            set(result["svgIds"]),
            {
                "oce-powertrain-svg",
                "oce-economics-svg",
                "oce-mpg-variants-svg",
                "oce-fleet-mass-svg",
                "oce-mpg-puzzle-svg",
                "oce-mpg-thermal-svg",
                "oce-mpg-detail-dwg-svg",
            },
        )
        self.assertEqual(result["svgNamespaces"], ["http://www.w3.org/2000/svg"] * 7)
        self.assertGreaterEqual(result["econYAxisX"], 84)
        self.assertEqual(len(result["econYLabels"]), 2)
        for label in result["econYLabels"]:
            self.assertEqual(label["anchor"], "end")
            self.assertLessEqual(label["x"], result["econYAxisX"] - 4)

        # Sliders update outputs, Reset restores baseline identically, and subsequent move clears live status.
        self.assertEqual(len(result["baselineOutputs"]), 5)
        self.assertNotEqual(result["baselineOutputs"], result["maxOutputs"])
        self.assertEqual(result["baselineOutputs"], result["resetOutputs"])
        self.assertIn("Reset all CLIENT_PREVIEW_UNREVIEWED sliders", result["liveAfterReset"])
        self.assertEqual(result["liveAfterSliderMove"], "")
        self.assertFalse(any(re.search(r"\b(NaN|undefined|Infinity)\b", s) for s in result["maxOutputs"]))
        # Verify 5-way AN-MPG-001A preview, rod<=bore-15 clamp, and variant-aware BOM drilldown.
        self.assertIn("Trapezoidal Screw-Jack", result["mpgScrewOutput"])
        self.assertIn("self-locking=true", result["mpgScrewOutput"])
        self.assertLessEqual(float(result["mpgRodClampedVal"]), 45.0)
        self.assertIn("PART-BAT-LFP-PACK", result["drillText"])
        self.assertIn("Assembly Sequence", result["drillText"])
        self.assertIn("PART-CHAIN-80-DRIVE", result["drillMpgChainText"])
        self.assertNotIn("PART-HYD-PUMP-10KW", result["drillMpgChainText"])

    def test_portfolio_summary_acyclic_sha256_and_invariants(self):
        receipt_bytes = (ROOT / PORTFOLIO_SUMMARY_REL).read_bytes()
        bundle_bytes = (ROOT / EXPLORER_BUNDLE_REL).read_bytes()
        html_bytes = (ROOT / EXPLORER_HTML_REL).read_bytes()
        receipt_text = receipt_bytes.decode("ascii")
        receipt = json.loads(receipt_text)

        self.assertFalse(_false_owner_attribution(receipt_text))
        self.assertIsNone(re.search(r"/home/|/workspace/|/Users/|[A-Za-z]:\\Users\\|file://", receipt_text, re.I))

        # Strictly acyclic DAG: neither explorer artifact contains portfolio-summary.json's hash.
        receipt_sha = hashlib.sha256(receipt_bytes).hexdigest()
        self.assertNotIn(receipt_sha.encode("ascii"), bundle_bytes)
        self.assertNotIn(receipt_sha.encode("ascii"), html_bytes)
        self.assertNotIn(PORTFOLIO_SUMMARY_REL, receipt["artifact_pins"])

        # Every pinned artifact matches on-disk SHA-256 and exact byte length.
        for rel, pin in receipt["artifact_pins"].items():
            target = ROOT / rel
            self.assertTrue(target.is_file(), f"missing pinned artifact: {rel}")
            raw = target.read_bytes()
            self.assertEqual(pin["size_bytes"], len(raw), f"size mismatch for {rel}")
            self.assertEqual(pin["sha256"], hashlib.sha256(raw).hexdigest(), f"sha256 mismatch for {rel}")

        # Safety and packaging invariants.
        self.assertEqual(receipt["schema_version"], "1.0.0")
        self.assertEqual(receipt["package_version"], "0.5.0")
        bundle_doc = json.loads(bundle_bytes.decode("ascii"))
        self.assertEqual(bundle_doc["schema_version"], "1.10.0")
        mpg_sd = bundle_doc["mpg01_sim_and_detail"]
        self.assertEqual(mpg_sd["sim_analysis_id"], "AN-MPG-002A")
        self.assertEqual(mpg_sd["detail_analysis_id"], "AN-MPG-003A")
        self.assertEqual(len(mpg_sd["scenarios"]), 2)
        self.assertEqual(len(mpg_sd["fault_catalog"]), 7)
        self.assertEqual(len(mpg_sd["detail"]["component_fmea"]), 10)
        self.assertEqual(len(mpg_sd["detail"]["drawings"]), 3)
        mpg_lc = bundle_doc["mpg01_lifecycle_and_safety"]
        self.assertEqual(mpg_lc["bench_analysis_id"], "AN-MPG-004A")
        self.assertEqual(mpg_lc["electrical_analysis_id"], "AN-MPG-005A")
        self.assertEqual(mpg_lc["protection_settings_status"], "TBD")
        self.assertEqual(len(mpg_lc["chain_and_bench"]["gates"]), 7)
        self.assertEqual(mpg_lc["electrical_and_safety"]["sensor_matrix"]["bomSensorTotalCount"], 24)
        self.assertEqual(mpg_lc["manufacturing"]["qc_gates_count"], 20)
        self.assertEqual(len(mpg_lc["drawings"]), 2)
        mpg_fr = bundle_doc["mpg01_frame_and_recovery"]
        self.assertEqual(mpg_fr["analysis_id"], "AN-MPG-006A")
        self.assertEqual(mpg_fr["structural_design_status"], "TBD")
        self.assertEqual(len(mpg_fr["portal_frame_cases"]), 4)
        self.assertEqual(len(mpg_fr["degraded_recovery"]["scenarios"]), 2)
        self.assertEqual(len(mpg_fr["drawings"]), 1)
        self.assertEqual(mpg_fr["drawings"][0]["drawing_id"], "DWG-MPG-06")
        self.assertEqual(mpg_fr["cad_subassemblies"]["showroom_grounded_safety_primitives_count"], 30)
        self.assertEqual(len(mpg_fr["cad_subassemblies"]["render_modes"]), 17)
        self.assertEqual(len(mpg_fr["cad_subassemblies"]["modules"]), 20)
        self.assertIn("hpu_oil_cooler", mpg_fr["cad_subassemblies"]["render_modes"])
        self.assertIn("fire_cladding", mpg_fr["cad_subassemblies"]["render_modes"])
        self.assertIn("entry_ramp_bumper", mpg_fr["cad_subassemblies"]["render_modes"])
        self.assertIn("pv_canopy", mpg_fr["cad_subassemblies"]["render_modes"])
        self.assertIn("lfp_bess_ev", mpg_fr["cad_subassemblies"]["render_modes"])
        self.assertIn("interlock_v2_sensors", mpg_fr["cad_subassemblies"]["render_modes"])
        self.assertIn("hpu_oil_cooler_assembly", mpg_fr["cad_subassemblies"]["modules"])
        self.assertIn("fire_cladding_column_assembly", mpg_fr["cad_subassemblies"]["modules"])
        self.assertIn("entry_ramp_and_rear_bumper_assembly", mpg_fr["cad_subassemblies"]["modules"])
        self.assertIn("rooftop_pv_canopy_assembly", mpg_fr["cad_subassemblies"]["modules"])
        self.assertIn("lfp_bess_and_ev_dock_assembly", mpg_fr["cad_subassemblies"]["modules"])
        self.assertIn("interlock_v2_sensor_kit_assembly", mpg_fr["cad_subassemblies"]["modules"])
        mpg_ssf = bundle_doc["mpg01_sync_safety_foundation"]
        self.assertEqual(mpg_ssf["lift_sync_analysis_id"], "AN-MPG-007A")
        self.assertEqual(mpg_ssf["safety_case_analysis_id"], "AN-MPG-008A")
        self.assertEqual(mpg_ssf["foundation_analysis_id"], "AN-MPG-009A")
        self.assertEqual(mpg_ssf["foundation_design_status"], "TBD")
        self.assertIs(mpg_ssf["safety_case_release_authorized"], False)
        self.assertEqual(mpg_ssf["safety_case"]["total_minimal_cut_sets"], 24)
        self.assertEqual(mpg_ssf["safety_case"]["structural_order1_single_points"], 3)
        self.assertEqual(mpg_ssf["safety_case"]["broken_cross_references"], 0)
        self.assertIs(mpg_ssf["foundation"]["concrete_always_governs_over_steel"], True)
        self.assertIs(mpg_ssf["foundation"]["unbraced_4l_fails_200_250_breakout"], True)
        self.assertEqual([d["drawing_id"] for d in mpg_ssf["drawings"]], ["DWG-MPG-07", "DWG-MPG-08", "DWG-MPG-09"])
        mpg_cdf = bundle_doc["mpg01_climate_dynamics_fatigue"]
        self.assertEqual(mpg_cdf["erection_climate_analysis_id"], "AN-MPG-010A")
        self.assertEqual(mpg_cdf["dynamics_fatigue_analysis_id"], "AN-MPG-011A")
        self.assertEqual(mpg_cdf["erection_and_climate_design_status"], "TBD")
        self.assertEqual(mpg_cdf["dynamics_and_fatigue_design_status"], "TBD")
        self.assertIs(mpg_cdf["erection_and_climate"]["unadjusted_aisc303_binds_guides"], True)
        self.assertIs(mpg_cdf["erection_and_climate"]["shimmed_slotted_rail_maintains_clearance"], True)
        self.assertIs(mpg_cdf["erection_and_climate"]["service_props_pass_2x_proof"], True)
        self.assertIs(mpg_cdf["dynamics_and_fatigue"]["two_level_braced_near_60hz_hpu"], True)
        self.assertIs(mpg_cdf["dynamics_and_fatigue"]["four_level_unbraced_base_weld_fails"], True)
        self.assertIs(mpg_cdf["dynamics_and_fatigue"]["four_level_braced_base_weld_infinite"], True)
        self.assertEqual(len(mpg_cdf["dynamics_and_fatigue"]["modal_cases"]), 4)
        self.assertEqual(len(mpg_cdf["dynamics_and_fatigue"]["fatigue_details"]), 9)
        self.assertEqual(len(mpg_cdf["dynamics_and_fatigue"]["impact_cases"]), 5)
        self.assertEqual([d["drawing_id"] for d in mpg_cdf["drawings"]], ["DWG-MPG-10", "DWG-MPG-11"])
        mpg_hsf = bundle_doc["mpg01_hydraulics_space_frame"]
        self.assertEqual(mpg_hsf["hydraulics_acoustics_analysis_id"], "AN-MPG-012A")
        self.assertEqual(mpg_hsf["space_frame_analysis_id"], "AN-MPG-013A")
        self.assertEqual(mpg_hsf["hydraulics_and_acoustics_design_status"], "TBD")
        self.assertEqual(mpg_hsf["space_frame_design_status"], "TBD")
        self.assertIs(mpg_hsf["hydraulics_and_acoustics"]["all_transients_within_25mpa_hose"], True)
        self.assertIs(mpg_hsf["hydraulics_and_acoustics"]["shroud_50mm_passes_nighttime_15m"], True)
        self.assertIs(mpg_hsf["space_frame_3d"]["all_equilibrium_verified"], True)
        self.assertIs(mpg_hsf["space_frame_3d"]["parity_2d_to_3d_verified"], True)
        self.assertIs(mpg_hsf["space_frame_3d"]["cbox_4l_passes_h400_and_aisc"], True)
        self.assertEqual(len(mpg_hsf["space_frame_3d"]["models"]), 6)
        self.assertEqual([d["drawing_id"] for d in mpg_hsf["drawings"]], ["DWG-MPG-12", "DWG-MPG-13"])
        mpg_dfc = bundle_doc["mpg01_dispatch_fire_carbon"]
        self.assertEqual(mpg_dfc["dispatch_queue_analysis_id"], "AN-MPG-014A")
        self.assertEqual(mpg_dfc["fire_corrosion_carbon_analysis_id"], "AN-MPG-015A")
        self.assertEqual(mpg_dfc["dispatch_queue_design_status"], "TBD")
        self.assertEqual(mpg_dfc["fire_corrosion_carbon_design_status"], "TBD")
        self.assertIs(mpg_dfc["physical_validation_performed"], False)
        self.assertIs(mpg_dfc["fabrication_release"], False)
        self.assertIs(mpg_dfc["dispatch_queue"]["mg1_parity_verified"], True)
        self.assertEqual(mpg_dfc["dispatch_queue"]["summer_passive_fifo_lockouts"], 14)
        self.assertEqual(mpg_dfc["dispatch_queue"]["summer_active_cooler_lockouts"], 0)
        self.assertEqual(len(mpg_dfc["dispatch_queue"]["sweep_2l"]), 6)
        self.assertEqual(len(mpg_dfc["dispatch_queue"]["summer_policies"]), 4)
        self.assertIs(mpg_dfc["fire_corrosion_carbon"]["rk4_parity_verified"], True)
        self.assertIs(mpg_dfc["fire_corrosion_carbon"]["board_25mm_r60_both_columns"], True)
        self.assertEqual(len(mpg_dfc["fire_corrosion_carbon"]["fire_matrix"]), 27)
        self.assertEqual(len(mpg_dfc["fire_corrosion_carbon"]["corrosion_classes"]), 4)
        self.assertEqual(len(mpg_dfc["fire_corrosion_carbon"]["carbon_configs"]), 2)
        self.assertEqual([d["drawing_id"] for d in mpg_dfc["drawings"]], ["DWG-MPG-14", "DWG-MPG-15"])
        mpg_epe = bundle_doc["mpg01_ergonomics_power_ev"]
        self.assertEqual(mpg_epe["vehicle_ergonomics_analysis_id"], "AN-MPG-016A")
        self.assertEqual(mpg_epe["power_blackout_ev_analysis_id"], "AN-MPG-017A")
        self.assertEqual(mpg_epe["vehicle_ergonomics_design_status"], "TBD")
        self.assertEqual(mpg_epe["power_blackout_ev_design_status"], "TBD")
        self.assertIs(mpg_epe["physical_validation_performed"], False)
        self.assertIs(mpg_epe["fabrication_release"], False)
        self.assertIs(mpg_epe["vehicle_ergonomics"]["ramp_parity_verified"], True)
        self.assertIs(mpg_epe["vehicle_ergonomics"]["ackermann_parity_verified"], True)
        self.assertEqual(mpg_epe["vehicle_ergonomics"]["baseline_2l_mirror_pinch_count"], 3)
        self.assertEqual(len(mpg_epe["vehicle_ergonomics"]["vehicles"]), 4)
        self.assertEqual(len(mpg_epe["vehicle_ergonomics"]["portal_matrix"]), 12)
        self.assertEqual(len(mpg_epe["vehicle_ergonomics"]["ramp_matrix"]), 20)
        self.assertEqual(len(mpg_epe["vehicle_ergonomics"]["chock_matrix"]), 16)
        self.assertIs(mpg_epe["power_blackout_ev"]["evac_parity_verified"], True)
        self.assertIs(mpg_epe["power_blackout_ev"]["lfp_parity_verified"], True)
        self.assertEqual(mpg_epe["power_blackout_ev"]["two_level_evac_moves"], 7)
        self.assertEqual(mpg_epe["power_blackout_ev"]["four_level_evac_moves"], 36)
        self.assertEqual(len(mpg_epe["power_blackout_ev"]["evac_tiers"]), 6)
        self.assertEqual(len(mpg_epe["power_blackout_ev"]["feeder_scenarios"]), 4)
        self.assertEqual(len(mpg_epe["power_blackout_ev"]["pv_climates"]), 3)
        self.assertEqual(len(mpg_epe["power_blackout_ev"]["evse_cases"]), 4)
        self.assertEqual([d["drawing_id"] for d in mpg_epe["drawings"]], ["DWG-MPG-16", "DWG-MPG-17"])
        mpg_iv2 = bundle_doc["mpg01_interlock_v2"]
        self.assertEqual(mpg_iv2["platform"], "OCE-MPG-01")
        self.assertEqual(mpg_iv2["analysis_id"], "AN-MPG-018A")
        self.assertEqual(mpg_iv2["status"], "SIMULATED_UNREVIEWED")
        self.assertEqual(mpg_iv2["acceptance_status"], "NOT_ASSESSED")
        self.assertEqual(mpg_iv2["review_status"], "UNREVIEWED")
        self.assertIs(mpg_iv2["physical_validation_performed"], False)
        self.assertIs(mpg_iv2["fabrication_release"], False)
        self.assertIs(mpg_iv2["commercial_distribution_in_scope"], False)
        self.assertIs(mpg_iv2["safety_rated"], False)
        self.assertEqual(mpg_iv2["certification_status"], "NOT_CERTIFIED_PL_SIL_TBD")
        self.assertEqual(mpg_iv2["v2_setpoint_status"], "TBD")
        self.assertEqual(mpg_iv2["summary"]["total_invariants_passed"], 14)
        self.assertEqual(mpg_iv2["summary"]["total_invariants_count"], 14)
        self.assertEqual(mpg_iv2["summary"]["total_transitions_checked"], 2538)
        self.assertEqual(mpg_iv2["summary"]["total_counterexamples_found"], 0)
        self.assertEqual(mpg_iv2["summary"]["hil_scenarios_passed"], 13)
        self.assertEqual(mpg_iv2["summary"]["hil_scenarios_total"], 13)
        self.assertEqual(len(mpg_iv2["threshold_checks"]), 7)
        self.assertEqual(len(mpg_iv2["invariants"]), 14)
        self.assertEqual(sum(1 for i in mpg_iv2["invariants"] if i["generation"] == "v1"), 7)
        self.assertEqual(sum(1 for i in mpg_iv2["invariants"] if i["generation"] == "v2"), 7)
        self.assertEqual(len(mpg_iv2["hil_scenarios"]), 13)
        for sc in mpg_iv2["hil_scenarios"]:
            self.assertEqual(len(sc["step_trace"]), sc["steps_count"])
        self.assertEqual([d["drawing_id"] for d in mpg_iv2["drawings"]], ["DWG-MPG-18"])
        acms_sum = bundle_doc["acms01_summary"]
        self.assertEqual(acms_sum["corpus_pins_matched"], acms_sum["corpus_pins_total"])
        self.assertGreaterEqual(acms_sum["corpus_pins_total"], 13)
        self.assertIs(acms_sum["adr0002_all_clauses_aligned"], True)
        self.assertEqual(acms_sum["engineering_contradictions_failed"], 10)
        self.assertEqual(len(acms_sum["tier_a_hardware_packages"]), 5)
        self.assertEqual(len(acms_sum["ctl01_tbd_sizing_analyses"]), 4)
        self.assertTrue(any(p["screen_budget_exceeded"] for p in acms_sum["tier_a_hardware_packages"]))
        self.assertEqual(receipt["runtime_dependencies_count"], 0)
        self.assertEqual(receipt["scad_in_src_or_wheel"], 0)
        self.assertEqual(receipt["tracked_openscad_source_count"], 55)
        self.assertIs(receipt["physical_validation_performed"], False)
        self.assertIs(receipt["construction_authorized"], False)
        self.assertIs(receipt["fabrication_release"], False)
        self.assertIs(receipt["operational_release"], False)
        self.assertEqual(receipt["readiness_summary"]["lifecycle_gates_met"], 0)
        self.assertEqual(receipt["readiness_summary"]["lifecycle_gates_total"], 8)
        self.assertEqual(receipt["readiness_summary"]["bunker_human_gates_resolved"], 0)
        self.assertEqual(receipt["readiness_summary"]["bunker_human_gates_total"], 15)
        self.assertIsNone(receipt["settlement_007_summary"]["tier_2_total_mass_kg"])
        mpg_sum = receipt["mpg01_and_catalog_summary"]
        self.assertEqual(mpg_sum["mpg_analysis_id"], "AN-MPG-001A")
        self.assertEqual(mpg_sum["acceptance_status"], "NOT_ASSESSED")
        self.assertEqual(mpg_sum["review_status"], "UNREVIEWED")
        self.assertEqual(mpg_sum["equipment_total"], 27)
        self.assertEqual(mpg_sum["shared_parts_total"], 26)
        self.assertEqual(mpg_sum["applications_total"], 38)
        self.assertEqual(mpg_sum["showroom_export_artifact_count"], 15)

    def test_drift_detection_fails_closed_in_cli_and_validation(self):
        with tempfile.TemporaryDirectory(prefix="oce-explorer-drift-") as directory:
            repo_copy = _copy_full_checkout(Path(directory))
            # Tamper with docs/index.html
            (repo_copy / EXPLORER_HTML_REL).write_text("<!DOCTYPE html>\n<!-- tampered -->\n", encoding="ascii")
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = cli.main(["build-explorer", "--root", str(repo_copy), "--check"])
            self.assertEqual(rc, 1)
            self.assertIn("DRIFT:", stderr.getvalue())

            report = validate_repository(repo_copy)
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["explorerArtifactsChecked"], 0)
            self.assertTrue(any("offline explorer" in err for err in report["errors"]), report["errors"])

            # Restore index.html and tamper only with portfolio-summary.json
            (repo_copy / EXPLORER_HTML_REL).write_bytes((ROOT / EXPLORER_HTML_REL).read_bytes())
            bad_receipt = json.loads((ROOT / PORTFOLIO_SUMMARY_REL).read_text(encoding="ascii"))
            bad_receipt["notice"] = "Tampered notice"
            (repo_copy / PORTFOLIO_SUMMARY_REL).write_text(json.dumps(bad_receipt, indent=2) + "\n", encoding="ascii")
            stdout2, stderr2 = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout2), contextlib.redirect_stderr(stderr2):
                rc2 = cli.main(["portfolio-summary", "--root", str(repo_copy), "--check"])
            self.assertEqual(rc2, 1)
            self.assertIn("DRIFT:", stderr2.getvalue())

            report2 = validate_repository(repo_copy)
            self.assertEqual(report2["status"], "failed")
            self.assertEqual(report2["explorerArtifactsChecked"], 1)
            self.assertEqual(report2["portfolioSummaryChecked"], 0)
            self.assertTrue(any("portfolio summary" in err for err in report2["errors"]), report2["errors"])

    def test_explorer_bundle_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/explorer-bundle.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads((ROOT / EXPLORER_BUNDLE_REL).read_text(encoding="ascii"))
        self.assertEqual(doc["schema_version"], "1.10.0")
        validator.validate(doc)

        # Backward compatibility: checkpoints 1.0.0..1.9.0 remain valid.
        compat_v100 = copy.deepcopy(doc)
        compat_v100["schema_version"] = "1.0.0"
        del compat_v100["acms01_summary"]
        del compat_v100["mpg01_sim_and_detail"]
        del compat_v100["mpg01_lifecycle_and_safety"]
        del compat_v100["mpg01_frame_and_recovery"]
        del compat_v100["mpg01_sync_safety_foundation"]
        del compat_v100["mpg01_climate_dynamics_fatigue"]
        del compat_v100["mpg01_hydraulics_space_frame"]
        del compat_v100["mpg01_dispatch_fire_carbon"]
        del compat_v100["mpg01_ergonomics_power_ev"]
        del compat_v100["mpg01_interlock_v2"]
        validator.validate(compat_v100)

        compat_v110 = copy.deepcopy(doc)
        compat_v110["schema_version"] = "1.1.0"
        del compat_v110["mpg01_sim_and_detail"]
        del compat_v110["mpg01_lifecycle_and_safety"]
        del compat_v110["mpg01_frame_and_recovery"]
        del compat_v110["mpg01_sync_safety_foundation"]
        del compat_v110["mpg01_climate_dynamics_fatigue"]
        del compat_v110["mpg01_hydraulics_space_frame"]
        del compat_v110["mpg01_dispatch_fire_carbon"]
        del compat_v110["mpg01_ergonomics_power_ev"]
        del compat_v110["mpg01_interlock_v2"]
        validator.validate(compat_v110)

        compat_v120 = copy.deepcopy(doc)
        compat_v120["schema_version"] = "1.2.0"
        del compat_v120["mpg01_lifecycle_and_safety"]
        del compat_v120["mpg01_frame_and_recovery"]
        del compat_v120["mpg01_sync_safety_foundation"]
        del compat_v120["mpg01_climate_dynamics_fatigue"]
        del compat_v120["mpg01_hydraulics_space_frame"]
        del compat_v120["mpg01_dispatch_fire_carbon"]
        del compat_v120["mpg01_ergonomics_power_ev"]
        del compat_v120["mpg01_interlock_v2"]
        validator.validate(compat_v120)

        compat_v130 = copy.deepcopy(doc)
        compat_v130["schema_version"] = "1.3.0"
        del compat_v130["mpg01_frame_and_recovery"]
        del compat_v130["mpg01_sync_safety_foundation"]
        del compat_v130["mpg01_climate_dynamics_fatigue"]
        del compat_v130["mpg01_hydraulics_space_frame"]
        del compat_v130["mpg01_dispatch_fire_carbon"]
        del compat_v130["mpg01_ergonomics_power_ev"]
        del compat_v130["mpg01_interlock_v2"]
        validator.validate(compat_v130)

        compat_v140 = copy.deepcopy(doc)
        compat_v140["schema_version"] = "1.4.0"
        del compat_v140["mpg01_sync_safety_foundation"]
        del compat_v140["mpg01_climate_dynamics_fatigue"]
        del compat_v140["mpg01_hydraulics_space_frame"]
        del compat_v140["mpg01_dispatch_fire_carbon"]
        del compat_v140["mpg01_ergonomics_power_ev"]
        del compat_v140["mpg01_interlock_v2"]
        validator.validate(compat_v140)

        compat_v150 = copy.deepcopy(doc)
        compat_v150["schema_version"] = "1.5.0"
        del compat_v150["mpg01_climate_dynamics_fatigue"]
        del compat_v150["mpg01_hydraulics_space_frame"]
        del compat_v150["mpg01_dispatch_fire_carbon"]
        del compat_v150["mpg01_ergonomics_power_ev"]
        del compat_v150["mpg01_interlock_v2"]
        validator.validate(compat_v150)

        compat_v160 = copy.deepcopy(doc)
        compat_v160["schema_version"] = "1.6.0"
        del compat_v160["mpg01_hydraulics_space_frame"]
        del compat_v160["mpg01_dispatch_fire_carbon"]
        del compat_v160["mpg01_ergonomics_power_ev"]
        del compat_v160["mpg01_interlock_v2"]
        validator.validate(compat_v160)

        compat_v170 = copy.deepcopy(doc)
        compat_v170["schema_version"] = "1.7.0"
        del compat_v170["mpg01_dispatch_fire_carbon"]
        del compat_v170["mpg01_ergonomics_power_ev"]
        del compat_v170["mpg01_interlock_v2"]
        validator.validate(compat_v170)

        compat_v180 = copy.deepcopy(doc)
        compat_v180["schema_version"] = "1.8.0"
        del compat_v180["mpg01_ergonomics_power_ev"]
        del compat_v180["mpg01_interlock_v2"]
        validator.validate(compat_v180)

        compat_v190 = copy.deepcopy(doc)
        compat_v190["schema_version"] = "1.9.0"
        del compat_v190["mpg01_interlock_v2"]
        validator.validate(compat_v190)

        # Negative cases: missing mpg01_interlock_v2 on 1.10.0, missing mpg01_ergonomics_power_ev, etc.
        bad_v1100_no_iv2 = copy.deepcopy(doc)
        del bad_v1100_no_iv2["mpg01_interlock_v2"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v1100_no_iv2)
        bad_v1100_iv2_extra = copy.deepcopy(doc)
        bad_v1100_iv2_extra["mpg01_interlock_v2"]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v1100_iv2_extra)
        bad_v190_no_epe = copy.deepcopy(doc)
        del bad_v190_no_epe["mpg01_ergonomics_power_ev"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v190_no_epe)
        bad_v190_epe_extra = copy.deepcopy(doc)
        bad_v190_epe_extra["mpg01_ergonomics_power_ev"]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v190_epe_extra)
        bad_v180_no_dfc = copy.deepcopy(doc)
        del bad_v180_no_dfc["mpg01_dispatch_fire_carbon"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v180_no_dfc)
        bad_v180_dfc_extra = copy.deepcopy(doc)
        bad_v180_dfc_extra["mpg01_dispatch_fire_carbon"]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v180_dfc_extra)
        bad_v170_no_hsf = copy.deepcopy(doc)
        del bad_v170_no_hsf["mpg01_hydraulics_space_frame"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v170_no_hsf)
        bad_v160_no_cdf = copy.deepcopy(doc)
        del bad_v160_no_cdf["mpg01_climate_dynamics_fatigue"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v160_no_cdf)
        bad_v150_no_ssf = copy.deepcopy(doc)
        del bad_v150_no_ssf["mpg01_sync_safety_foundation"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v150_no_ssf)
        bad_v140_no_fr = copy.deepcopy(doc)
        del bad_v140_no_fr["mpg01_frame_and_recovery"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v140_no_fr)
        bad_v130_no_lc = copy.deepcopy(doc)
        del bad_v130_no_lc["mpg01_lifecycle_and_safety"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v130_no_lc)

        bad_v120_no_mpg = copy.deepcopy(doc)
        del bad_v120_no_mpg["mpg01_sim_and_detail"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v120_no_mpg)

        bad_v120_no_acms = copy.deepcopy(doc)
        del bad_v120_no_acms["acms01_summary"]
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_v120_no_acms)

        bad_mpg_extra = copy.deepcopy(doc)
        bad_mpg_extra["mpg01_sim_and_detail"]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_mpg_extra)

        bad_mpg_fmea = copy.deepcopy(doc)
        bad_mpg_fmea["mpg01_sim_and_detail"]["detail"]["component_fmea"][0]["reviewStatus"] = "APPROVED"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_mpg_fmea)

        bad_acms_extra = copy.deepcopy(doc)
        bad_acms_extra["acms01_summary"]["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_extra)

        bad_acms_hab = copy.deepcopy(doc)
        bad_acms_hab["acms01_summary"]["bunker_habitable"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_hab)

        bad_acms_gates = copy.deepcopy(doc)
        bad_acms_gates["acms01_summary"]["gates_signed"] = -1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_gates)

        bad_acms_pins = copy.deepcopy(doc)
        bad_acms_pins["acms01_summary"]["corpus_pins_matched"] = "13"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_pins)

        bad_acms_hw = copy.deepcopy(doc)
        bad_acms_hw["acms01_summary"]["tier_a_hardware_packages"][0]["bom_item_count"] = 0
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_hw)

        bad_acms_tbd = copy.deepcopy(doc)
        bad_acms_tbd["acms01_summary"]["ctl01_tbd_sizing_analyses"][0]["candidate_status"] = "RELEASED"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_acms_tbd)

        bad_extra = copy.deepcopy(doc)
        bad_extra["unexpectedKey"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_gate = copy.deepcopy(doc)
        bad_gate["bunker"]["human_gates"][0]["status"] = "RESOLVED"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_gate)

        bad_mass = copy.deepcopy(doc)
        bad_mass["campaign_bom_s007"]["tier_2_r0_cap_inc_concept"]["tier_2_total_mass_kg"] = 12.5
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_mass)

        bad_cdn = copy.deepcopy(doc)
        bad_cdn["repository_invariants"]["external_cdn_dependencies"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_cdn)

    def test_portfolio_summary_schema_validation_optional_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("optional jsonschema is not installed")
        schema = json.loads((ROOT / "schemas/portfolio-summary.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        doc = json.loads((ROOT / PORTFOLIO_SUMMARY_REL).read_text(encoding="ascii"))
        validator.validate(doc)

        # Negative cases: unknown key, scad_in_src_or_wheel != 0, bad sha256, fabrication_release true.
        bad_extra = copy.deepcopy(doc)
        bad_extra["generatedAt"] = "2026-01-01T00:00:00Z"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_extra)

        bad_scad = copy.deepcopy(doc)
        bad_scad["scad_in_src_or_wheel"] = 1
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_scad)

        bad_sha = copy.deepcopy(doc)
        bad_sha["artifact_pins"][EXPLORER_HTML_REL]["sha256"] = "not-a-hex-hash"
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_sha)

        bad_release = copy.deepcopy(doc)
        bad_release["fabrication_release"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator.validate(bad_release)

    def test_explorer_html_dark_print_reset_noscript_and_individual_camera_framing(self):
        import math
        import re
        from open_construction_equipment.equipment_catalog import (
            CATALOG_DATABASE_REL,
            _primitive_aabb,
            load_equipment_database,
            resolve_equipment_primitives,
        )

        html = (ROOT / EXPLORER_HTML_REL).read_text(encoding="ascii")
        self.assertIn("color-scheme: light;", html)
        self.assertIn("--text: #000;", html)
        self.assertIn(".sr-figure .slider-row", html)
        self.assertIn("<noscript><style>.tablist{display:none!important;}</style></noscript>", html)
        self.assertIn("if (wz - ex[2] < minZ) { minZ = wz - ex[2]; }", html)
        self.assertIn("Math.max(b.radius * 2.75, b.dz * 2.3)", html)
        self.assertIn("target: [b.cx, b.cy, b.cz * 0.92]", html)
        self.assertIn("var individualHalf = Math.max(6, Math.ceil(Math.max(activeBounds.dx, activeBounds.dy) * 0.6));", html)

        # Cascade check: @media print must follow @media (prefers-color-scheme: dark) and
        # reset every custom property overridden in dark mode.
        dark_idx = html.index("@media (prefers-color-scheme: dark)")
        print_idx = html.index("@media print")
        self.assertGreater(print_idx, dark_idx)
        dark_block = html[dark_idx : html.index("    * { box-sizing: border-box; }", dark_idx)]
        print_block = html[print_idx : html.index("  </style>", print_idx)]
        dark_vars = set(re.findall(r"(--[a-z0-9-]+)\s*:", dark_block))
        print_vars = set(re.findall(r"(--[a-z0-9-]+)\s*:", print_block))
        self.assertTrue(dark_vars)
        self.assertTrue(dark_vars.issubset(print_vars), f"unreset dark vars in @media print: {sorted(dark_vars - print_vars)}")

        # Geometric framing check: individual fitCamera() must keep every AABB corner of
        # every equipment entry and application variant strictly inside the 16:9 viewport.
        db = load_equipment_database(ROOT / CATALOG_DATABASE_REL)
        css_w, css_h = 960.0, 540.0
        fov_scale = css_h * 1.15
        checked_variants = 0
        for eq in db["equipment"]:
            apps = [a["application_id"] for a in eq.get("applications", [])] or [None]
            for app_id in apps:
                checked_variants += 1
                prims = resolve_equipment_primitives(eq, app_id)
                boxes = [_primitive_aabb(pr, 0.0) for pr in prims]
                min_x = min(b[0] for b in boxes)
                max_x = max(b[1] for b in boxes)
                min_y = min(b[2] for b in boxes)
                max_y = max(b[3] for b in boxes)
                min_z = min(b[4] for b in boxes)
                max_z = max(b[5] for b in boxes)
                cx, cy, cz = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5
                dx, dy, dz = max_x - min_x, max_y - min_y, max_z - min_z
                radius = max(0.8, 0.5 * math.sqrt(dx * dx + dy * dy + dz * dz))
                yaw, pitch = 0.72, 0.36
                dist = max(max(1.2, radius * 0.55), min(max(40.0, radius * 6.5), max(radius * 2.75, dz * 2.3)))
                target = (cx, cy, cz * 0.92)
                eye = (
                    target[0] + dist * math.cos(pitch) * math.cos(yaw),
                    target[1] + dist * math.cos(pitch) * math.sin(yaw),
                    target[2] + dist * math.sin(pitch),
                )
                fwd = [target[i] - eye[i] for i in range(3)]
                flen = math.sqrt(sum(v * v for v in fwd))
                fwd = [v / flen for v in fwd]
                rgt = [fwd[1], -fwd[0], 0.0]
                rlen = math.sqrt(rgt[0] ** 2 + rgt[1] ** 2)
                rgt = [rgt[0] / rlen, rgt[1] / rlen, 0.0]
                cup = [
                    rgt[1] * fwd[2] - rgt[2] * fwd[1],
                    rgt[2] * fwd[0] - rgt[0] * fwd[2],
                    rgt[0] * fwd[1] - rgt[1] * fwd[0],
                ]
                for px in (min_x, max_x):
                    for py in (min_y, max_y):
                        for pz in (min_z, max_z):
                            vx, vy, vz = px - eye[0], py - eye[1], pz - eye[2]
                            czp = vx * fwd[0] + vy * fwd[1] + vz * fwd[2]
                            self.assertGreater(czp, 0.25, f"{eq['equipment_id']} ({app_id}) behind near plane")
                            sx = css_w * 0.5 + ((vx * rgt[0] + vy * rgt[1] + vz * rgt[2]) / czp) * fov_scale
                            sy = css_h * 0.54 - ((vx * cup[0] + vy * cup[1] + vz * cup[2]) / czp) * fov_scale
                            self.assertGreaterEqual(sx, 0.0, f"{eq['equipment_id']} ({app_id}) clipped left")
                            self.assertLessEqual(sx, css_w, f"{eq['equipment_id']} ({app_id}) clipped right")
                            self.assertGreaterEqual(sy, 0.0, f"{eq['equipment_id']} ({app_id}) clipped top")
                            self.assertLessEqual(sy, css_h, f"{eq['equipment_id']} ({app_id}) clipped bottom")
        self.assertGreaterEqual(checked_variants, 25)


if __name__ == "__main__":
    unittest.main()

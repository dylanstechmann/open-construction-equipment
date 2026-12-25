# SPDX-License-Identifier: Apache-2.0
"""Offline zero-CDN interactive studio generator for ACMS-V2 Machine-First Engineering.

Generates ``docs/acms-v2-machines.html`` with exact SHA-256 CSP, pure ASCII,
zero external URLs, and interactive controls for the 4 Super-Machine platforms
(M-EARTH, M-PRESS, M-SET, M-SERVE), V2 Mansion / V3 Compression-Arch Bunker /
V4 Climbing Apartment compiler switcher, energy/active-MEP teardown, 11-contradiction
closure matrix, and 6-DOF compliant dynamics verification.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
from typing import Any

from .acms_io import atomic_write_bytes, safe_inline_json
from .acms_v2_compiler import compile_all_acms_v2_variants
from .acms_v2_dynamics import run_acms_v2_dynamics_suite
from .acms_v2_physics import (
    ACMS_V2_HARDWARE_PACKAGES,
    ACMS_V2_SCHEMA_VERSION,
    run_acms_v2_physics_suite,
)
from .acms_v2_rig0 import run_acms_v2_rig0_suite
from .acms_v2_rig1 import run_acms_v2_rig1_suite
from .acms_v2_rig2 import run_acms_v2_rig2_suite
from .acms_v2_rig3 import run_acms_v2_rig3_suite
from .acms_v2_rig4 import run_acms_v2_rig4_suite
from .acms_v2_rig5 import run_acms_v2_rig5_suite
from .acms_v2_feedstock_cells import run_acms_v2_cells_suite
from .acms_v2_fleet_bootstrap import run_acms_v2_fleet_suite
from .engineering import ANALYSIS_STATUS_ID

ACMS_V2_HTML_REL = "docs/acms-v2-machines.html"
ACMS_V2_SUITE_SCHEMA = "open-construction-equipment/acms-v2-suite/1"


def build_acms_v2_suite_bundle() -> dict[str, Any]:
    """Assemble the complete deterministic ACMS-V2 suite JSON bundle (wheel-runnable)."""
    physics = run_acms_v2_physics_suite()
    dynamics = run_acms_v2_dynamics_suite()
    compiled = compile_all_acms_v2_variants()
    hw_list = [
        {
            "packageKey": spec.package_key,
            "equipmentId": spec.equipment_id,
            "code": spec.code,
            "analysisId": spec.analysis_id,
            "assetId": spec.asset_id,
            "hardwareDir": spec.hardware_dir,
            "bomRel": spec.bom_rel,
            "scadConceptRel": spec.scad_concept_rel,
            "envelope_m": list(spec.envelope_m),
            "replacesLegacy": list(spec.replaces_legacy),
        }
        for spec in ACMS_V2_HARDWARE_PACKAGES
    ]
    return {
        "schema": ACMS_V2_SUITE_SCHEMA,
        "schemaVersion": ACMS_V2_SCHEMA_VERSION,
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "physicalValidationPerformed": False,
        "physics": physics,
        "dynamics": dynamics,
        "compiledVariants": compiled,
        "hardwarePackages": hw_list,
    }


def serialize_acms_v2_bundle_json(bundle: dict[str, Any]) -> str:
    return json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"


def _sha256_sri(text: str) -> str:
    digest = hashlib.sha256(text.encode("ascii")).digest()
    return "sha256-" + base64.b64encode(digest).decode("ascii")


_STUDIO_CSS = """
:root {
  --bg: #0f1419;
  --panel: #171f27;
  --panel-alt: #1d2732;
  --border: #2c3a49;
  --ink: #ecf2f8;
  --muted: #9eb0c3;
  --accent: #38bdf8;
  --accent2: #f59e0b;
  --ok: #22c55e;
  --warn: #f97316;
  --bad: #ef4444;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --sans: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: var(--sans);
  background: var(--bg);
  color: var(--ink);
  line-height: 1.5;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
a:focus-visible, button:focus-visible, input:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.wrap { max-width: 1320px; margin: 0 auto; padding: 20px; }
header.hero {
  background: linear-gradient(135deg, #162231 0%, #101720 100%);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 20px 24px;
  margin-bottom: 18px;
}
.eyebrow {
  display: inline-block;
  font-size: 12px;
  font-family: var(--mono);
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--accent2);
  background: rgba(245, 158, 11, 0.12);
  border: 1px solid rgba(245, 158, 11, 0.4);
  padding: 3px 10px;
  border-radius: 999px;
}
h1 { margin: 10px 0 8px; font-size: 26px; line-height: 1.2; }
h2 { margin: 0 0 12px; font-size: 18px; color: var(--accent); }
h3 { margin: 0 0 8px; font-size: 15px; color: var(--ink); }
.sub { color: var(--muted); margin: 0 0 14px; font-size: 14px; }
.banner {
  background: rgba(249, 115, 22, 0.12);
  border: 1px solid rgba(249, 115, 22, 0.45);
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  color: #fed7aa;
}
.nav-links { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 12px; font-size: 13px; }
.nav-links a {
  padding: 4px 10px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--panel-alt);
}
.kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}
.kpi {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
}
.kpi .val { font-size: 22px; font-weight: 700; font-family: var(--mono); color: var(--accent); }
.kpi .val.ok { color: var(--ok); }
.kpi .val.warn { color: var(--accent2); }
.kpi .lbl { font-size: 12px; color: var(--muted); margin-top: 4px; }
.tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
.tab-btn {
  background: var(--panel);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}
.tab-btn[aria-selected="true"] {
  background: var(--accent);
  color: #08121c;
  border-color: var(--accent);
}
.panel {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 18px;
  margin-bottom: 16px;
}
.hidden { display: none; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; }
.card {
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px;
}
.controls { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; margin-bottom: 12px; }
.controls label { font-size: 13px; color: var(--muted); display: flex; align-items: center; gap: 8px; }
input[type="range"] { accent-color: var(--accent); }
.pill {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 600;
}
.pill.ok { background: rgba(34, 197, 94, 0.18); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.5); }
.pill.bad { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.5); }
.pill.warn { background: rgba(245, 158, 11, 0.18); color: #fde68a; border: 1px solid rgba(245, 158, 11, 0.5); }
table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; }
.num { text-align: right; font-family: var(--mono); white-space: nowrap; }
svg.viz { width: 100%; height: auto; background: #0c1116; border: 1px solid var(--border); border-radius: 8px; display: block; }
.variant-bar { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
.var-btn, .fc-var-btn, .r0-site-btn, .fb-mode-btn {
  background: var(--panel-alt);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 7px 12px;
  font-size: 13px;
  font-family: var(--mono);
  cursor: pointer;
}
.var-btn[aria-pressed="true"], .fc-var-btn[aria-pressed="true"], .r0-site-btn[aria-pressed="true"], .fb-mode-btn[aria-pressed="true"] { background: var(--accent2); color: #0a0f14; border-color: var(--accent2); font-weight: 700; }
.mt-10 { margin-top: 10px; }
.mt-12 { margin-top: 12px; }
.mt-16 { margin-top: 16px; }
.rigs-ol { margin: 8px 0 0 18px; padding: 0; font-size: 13px; }
footer { margin-top: 20px; font-size: 12px; color: var(--muted); text-align: center; }
@media print {
  body { background: #fff; color: #111; }
  .panel, .card, .kpi, header.hero { background: #fff; color: #111; border-color: #bbb; }
  .hidden { display: block !important; }
  .tabs, .variant-bar { display: none; }
}
""".strip()


_STUDIO_JS = r"""
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("acms-v2-data").textContent);
  var RIGS = JSON.parse(document.getElementById("acms-v2-rigs").textContent);
  var activeVariant = "V2";

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    }
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function svgEl(tag, attrs, text) {
    var node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    }
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  // Tab switching with WAI-ARIA roving tabindex & keyboard support
  var tabButtons = Array.prototype.slice.call(document.querySelectorAll(".tab-btn"));
  var tabPanels = Array.prototype.slice.call(document.querySelectorAll(".tab-panel"));
  function activateTab(tabId, moveFocus) {
    tabButtons.forEach(function (btn) {
      var sel = btn.getAttribute("data-tab") === tabId;
      btn.setAttribute("aria-selected", sel ? "true" : "false");
      btn.setAttribute("tabindex", sel ? "0" : "-1");
      if (sel && moveFocus) btn.focus();
    });
    tabPanels.forEach(function (p) {
      if (p.id === tabId) p.classList.remove("hidden");
      else p.classList.add("hidden");
    });
  }
  tabButtons.forEach(function (btn, idx) {
    btn.addEventListener("click", function () { activateTab(btn.getAttribute("data-tab"), false); });
    btn.addEventListener("keydown", function (ev) {
      var nextIdx = null;
      if (ev.key === "ArrowRight") nextIdx = (idx + 1) % tabButtons.length;
      else if (ev.key === "ArrowLeft") nextIdx = (idx - 1 + tabButtons.length) % tabButtons.length;
      else if (ev.key === "Home") nextIdx = 0;
      else if (ev.key === "End") nextIdx = tabButtons.length - 1;
      if (nextIdx !== null) {
        ev.preventDefault();
        activateTab(tabButtons[nextIdx].getAttribute("data-tab"), true);
      }
    });
  });

  // 1. Render 4 Super-Machine Cards + Truss/CDPR SVG + Braking Interactive Gauge
  function renderMachinesTab() {
    var phys = DATA.physics;
    var trSpan = Number(document.getElementById("truss-span-slider").value);
    var trDepth = Number(document.getElementById("truss-depth-slider").value);
    document.getElementById("truss-span-val").textContent = trSpan.toFixed(0) + " m";
    document.getElementById("truss-depth-val").textContent = trDepth.toFixed(1) + " m";

    // Live twin-truss 2,500 kg deflection calculation (3x CHS 88.9x5.0 mm per truss)
    var dO = 0.0889, tW = 0.005, dI = dO - 2 * tW;
    var aC = (Math.PI / 4) * (dO * dO - dI * dI);
    var iC = (Math.PI / 64) * (Math.pow(dO, 4) - Math.pow(dI, 4));
    var ixTruss = 3 * iC + 2 * aC * Math.pow(trDepth / 3, 2) + aC * Math.pow((2 * trDepth) / 3, 2);
    var wPerTruss = 1250 * 9.80665;
    var deflMm = (wPerTruss * Math.pow(trSpan, 3)) / (48 * 200e9 * ixTruss) * 1000;
    var cdprRoofSagMm = phys.superMachinePlatforms.mSet.cdprFalsificationCounterfactual.elevationSweeps[2].staticSag_m * 1000;
    document.getElementById("truss-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] Twin-Truss Live Sag (2.5 t): " + deflMm.toFixed(2) + " mm (L/" + Math.round((trSpan * 1000) / deflMm) +
      ") -> Active Laser-Tracker Z-Servo <= 0.50 mm | Rejected CDPR Roof Sag: " + cdprRoofSagMm.toFixed(0) + " mm";

    var svg = document.getElementById("truss-svg");
    clearNode(svg);
    svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    svg.appendChild(svgEl("text", { x: 16, y: 22, fill: "#9eb0c3", "font-size": 12, "font-family": "monospace" },
      "M-SET Open-Web Triangular Truss (" + trSpan + " m span, " + trDepth.toFixed(1) + " m depth, 41.9 kg/m)"));
    // Draw masts and triangulated truss
    svg.appendChild(svgEl("rect", { x: 32, y: 40, width: 16, height: 130, fill: "#475569" }));
    svg.appendChild(svgEl("rect", { x: 592, y: 40, width: 16, height: 130, fill: "#475569" }));
    var topY = 55;
    var botY = 55 + Math.round(trDepth * 26);
    svg.appendChild(svgEl("line", { x1: 48, y1: topY, x2: 592, y2: topY, stroke: "#38bdf8", "stroke-width": 4 }));
    svg.appendChild(svgEl("line", { x1: 48, y1: botY, x2: 592, y2: botY, stroke: "#38bdf8", "stroke-width": 4 }));
    var bays = 12;
    var dx = (592 - 48) / bays;
    for (var i = 0; i < bays; i++) {
      var x0 = 48 + i * dx;
      var x1 = x0 + dx;
      svg.appendChild(svgEl("line", { x1: x0, y1: botY, x2: x0 + dx / 2, y2: topY, stroke: "#7dd3fc", "stroke-width": 2 }));
      svg.appendChild(svgEl("line", { x1: x0 + dx / 2, y1: topY, x2: x1, y2: botY, stroke: "#7dd3fc", "stroke-width": 2 }));
    }
    // Setter head + block
    svg.appendChild(svgEl("rect", { x: 296, y: botY, width: 48, height: 22, fill: "#f59e0b", rx: 3 }));
    svg.appendChild(svgEl("rect", { x: 304, y: botY + 24, width: 32, height: 24, fill: "#d6b88e", stroke: "#78350f" }));
    svg.appendChild(svgEl("text", { x: 16, y: 178, fill: "#22c55e", "font-size": 11, "font-family": "monospace" },
      "22x-56x stiffer than HSS | Climbs V4 cores | Bridges V3 bunker trenches | Zero cable-wall clashes"));

    // Interactive 3-circuit brake fault slider
    var spd = Number(document.getElementById("brk-speed-slider").value);
    var grd = Number(document.getElementById("brk-grade-slider").value) / 100;
    document.getElementById("brk-speed-val").textContent = spd.toFixed(2) + " m/s";
    document.getElementById("brk-grade-val").textContent = Math.round(grd * 100) + "%";
    var gSin = 9.80665 * Math.sin(Math.atan(grd));
    var a2of3 = 3.50;
    var aNet = a2of3 - gSin;
    var v1 = spd + gSin * 0.10;
    var dStop = aNet > 0 ? (spd * 0.10 + 0.5 * gSin * 0.01 + (v1 * v1) / (2 * aNet)) : 99.9;
    var brkEl = document.getElementById("brk-readout");
    brkEl.textContent = "[CLIENT_PREVIEW_UNREVIEWED] M-EARTH 2-of-3 Single-Fault Stop: " + dStop.toFixed(3) + " m vs 1.200 m T4 limit (" +
      (dStop <= 1.20 ? "PASS" : "CAP SPEED") + ")";
    brkEl.className = "pill " + (dStop <= 1.20 ? "ok" : "bad");

    // Populate 6 V2 hardware packages table
    var tbody = document.getElementById("hw-v2-tbody");
    clearNode(tbody);
    DATA.hardwarePackages.forEach(function (pkg) {
      var tr = el("tr");
      tr.appendChild(el("td", null, pkg.equipmentId));
      tr.appendChild(el("td", null, pkg.analysisId));
      tr.appendChild(el("td", { class: "num" }, pkg.envelope_m.join(" x ") + " m"));
      tr.appendChild(el("td", null, pkg.replacesLegacy.join(", ")));
      tr.appendChild(el("td", null, pkg.hardwareDir));
      tbody.appendChild(tr);
    });
  }

  // 2. Render Compiler Hero (V2 Mansion default, 1-click toggle V0/V1/V2/V3/V4)
  function renderCompilerTab(vid) {
    activeVariant = vid;
    Array.prototype.slice.call(document.querySelectorAll(".var-btn")).forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-variant") === vid ? "true" : "false");
    });
    var doc = DATA.compiledVariants[vid];
    var st = doc.structureCompilation;
    var vlt = st.funicularVaultThrustCheck;
    var pt = st.postTensioningSchedule;
    var sp = doc.serviceSpineCompilation;
    var dag = doc.buildScheduleDag;

    document.getElementById("comp-title").textContent = doc.variantId + " - " + doc.title;
    document.getElementById("comp-meta").textContent =
      "Footprint: " + doc.footprint_m[0] + " x " + doc.footprint_m[1] + " m | Storeys: " + doc.storeys +
      " | Gross: " + doc.grossArea_m2 + " m^2 | Blocks: " + st.totalMacroBlocks +
      " | Vault SF: " + vlt.compressionSafetyFactor + " (Middle-Third Zero Tension: " +
      (vlt.thrustWithinMiddleThirdZeroTension ? "YES" : "NO") + ") | Spine Clashes: " + sp.geometricClashCount +
      " | 24/7 Makespan: " + dag.criticalPathMakespan_h + " h (" + dag.criticalPathMakespan_days + " d)";

    // Interactive SVG cross-section showing Funicular Vault + 2.70 m x 1.50 m Internal Spine + M-SERVE
    var secSvg = document.getElementById("compiler-section-svg");
    clearNode(secSvg);
    secSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 220, fill: "#0c1116" }));
    var isBunker = vid === "V3";
    if (isBunker) {
      secSvg.appendChild(svgEl("rect", { x: 16, y: 18, width: 608, height: 34, fill: "#3f2e21", opacity: "0.7" }));
      secSvg.appendChild(svgEl("text", { x: 26, y: 38, fill: "#fde68a", "font-size": 11, "font-family": "monospace" },
        "0.80 m Earth Cover + Dual HDPE Membrane (Inspectable from 2.0 m Outer Gallery)"));
    }
    // Funicular compression arch roof
    var archPath = "M 60 95 Q 320 " + (isBunker ? "36" : "52") + " 580 95 L 580 112 Q 320 " + (isBunker ? "56" : "70") + " 60 112 Z";
    secSvg.appendChild(svgEl("path", { d: archPath, fill: "#c2a882", stroke: "#f59e0b", "stroke-width": 1.5 }));
    // Left and right dry-pressed interlocking block walls + PT tendons
    secSvg.appendChild(svgEl("rect", { x: 60, y: 112, width: 24, height: 84, fill: "#a8906e" }));
    secSvg.appendChild(svgEl("rect", { x: 556, y: 112, width: 24, height: 84, fill: "#a8906e" }));
    secSvg.appendChild(svgEl("line", { x1: 72, y1: 98, x2: 72, y2: 198, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,2" }));
    secSvg.appendChild(svgEl("line", { x1: 568, y1: 98, x2: 568, y2: 198, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,2" }));
    // Internal 2.70 m x 1.50 m structural service spine + 0.60 m bay + M-SERVE
    secSvg.appendChild(svgEl("rect", { x: 250, y: 112, width: 140, height: 84, fill: "#172636", stroke: "#38bdf8" }));
    secSvg.appendChild(svgEl("rect", { x: 256, y: 132, width: 34, height: 62, fill: "#22c55e", opacity: "0.75" }));
    secSvg.appendChild(svgEl("rect", { x: 312, y: 150, width: 42, height: 44, fill: "#f97316" }));
    secSvg.appendChild(svgEl("text", { x: 256, y: 126, fill: "#7dd3fc", "font-size": 10, "font-family": "monospace" }, "2.70m Spine"));
    secSvg.appendChild(svgEl("text", { x: 314, y: 175, fill: "#0c1116", "font-size": 9, "font-weight": "bold", "font-family": "monospace" }, "M-SERVE"));
    // Foundation slab
    secSvg.appendChild(svgEl("rect", { x: 40, y: 196, width: 560, height: 14, fill: "#475569" }));
    secSvg.appendChild(svgEl("text", { x: 50, y: 207, fill: "#ecf2f8", "font-size": 10, "font-family": "monospace" },
      "Unbonded Recycled EAF PT Strands (" + pt.totalStrandMass_t + " t) | " + pt.replaceableSeismicShearFusesTotal +
      " Replaceable Seismic Fuses | " + sp.bayCount + " Zero-Clash Spine Bays"));

    // Build DAG Gantt SVG
    var ganttSvg = document.getElementById("compiler-gantt-svg");
    clearNode(ganttSvg);
    var totalH = dag.criticalPathMakespan_h;
    var rowH = 22;
    var svgH = 28 + dag.tasks.length * rowH;
    ganttSvg.setAttribute("viewBox", "0 0 640 " + svgH);
    ganttSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: svgH, fill: "#0c1116" }));
    var mColors = {
      "M-EARTH": "#eab308",
      "OCE-EXC-DEEP-01 + M-EARTH": "#eab308",
      "OCE-CTL-01 + OCE-COMP-01": "#eab308",
      "M-PRESS": "#38bdf8",
      "M-SET": "#f97316",
      "M-SERVE": "#22c55e"
    };
    dag.tasks.forEach(function (t, idx) {
      var y = 14 + idx * rowH;
      var xStart = 210 + (t.start_h / totalH) * 340;
      var wBar = Math.max(6, (t.duration_h / totalH) * 340);
      ganttSvg.appendChild(svgEl("text", { x: 8, y: y + 13, fill: "#cbd5e1", "font-size": 10, "font-family": "monospace" },
        t.id + " [" + t.machine + "]"));
      ganttSvg.appendChild(svgEl("rect", { x: xStart, y: y + 2, width: wBar, height: 14, rx: 3, fill: mColors[t.machine] || "#94a3b8" }));
      ganttSvg.appendChild(svgEl("text", { x: xStart + wBar + 4, y: y + 12, fill: "#9eb0c3", "font-size": 9, "font-family": "monospace" },
        t.start_h + "-" + t.finish_h + "h"));
    });

    // Variant special notes
    var specBox = document.getElementById("comp-specials");
    if (doc.variantSpecials.bunkerHydrostaticAndWaterproofing) {
      var b = doc.variantSpecials.bunkerHydrostaticAndWaterproofing;
      specBox.textContent = "V3 Buried Bunker Specials: Hydrostatic uplift " + (b.upliftForce_N / 1e6).toFixed(1) +
        " MN vs " + b.helicalAnchorCount + " helical anchors (" + (b.helicalAnchorCapacityTotal_N / 1e6).toFixed(1) +
        " MN, SF " + b.upliftSafetyFactorAnchorsOnly + " anchors-only / " + b.upliftSafetyFactorWithCover +
        " with cover); " + b.dualHdpeSeamLength_m + " m dual HDPE seams inspectable from 2.0 m outer gallery. " +
        b.nonHabitableGatesStatus;
    } else if (doc.variantSpecials.apartmentCoreClimbing) {
      var a = doc.variantSpecials.apartmentCoreClimbing;
      specBox.textContent = "V4 Multi-Storey Specials: " + a.storeys + " storeys (" + a.totalBuildingHeight_m +
        " m height), " + a.mSetMastClimbSteps + " M-SET core climb steps, pressurized two-stair core, 250 kg freight cartridge lift.";
    } else {
      specBox.textContent = "Dry-Stack Disassembly: " + (doc.nonDestructiveDryDisassemblyPreserved ? "100% preserved (un-tension PT strands -> zero demolition)" : "partial") +
        " | 100% of " + sp.bayCount + " bays machine-reachable by M-SERVE in Stage 5.";
    }
  }

  // 3. Energy & Active-MEP Teardown with interactive solar cents/kWh slider
  function renderEnergyTab() {
    var cents = Number(document.getElementById("solar-cents-slider").value);
    document.getElementById("solar-cents-val").textContent = cents.toFixed(1) + " cents/kWh";
    var usdPerKwh = cents / 100.0;
    var v2 = DATA.physics.variantThermodynamics.variants.V2.acmsV2MachineNative;
    var v1 = DATA.physics.variantThermodynamics.variants.V1.acmsV2MachineNative;
    document.getElementById("energy-headline").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] At " + cents.toFixed(1) + " c/kWh solar electricity: 150 m^2 House (" +
      v1.totalEnergy_MWh.toFixed(2) + " MWh) = $" +
      Math.round(v1.totalEnergy_MWh * 1000 * usdPerKwh) + " energy floor | 600 m^2 Mansion (" +
      v2.totalEnergy_MWh.toFixed(2) + " MWh) = $" +
      Math.round(v2.totalEnergy_MWh * 1000 * usdPerKwh) + " energy floor (vs DD03 972 MWh = $" +
      Math.round(972 * 1000 * usdPerKwh) + ")";

    var ptbody = document.getElementById("passive-tbody");
    clearNode(ptbody);
    v2.passiveBreakdown.forEach(function (row) {
      var tr = el("tr");
      tr.appendChild(el("td", null, row.label));
      tr.appendChild(el("td", { class: "num" }, row.mass_t.toFixed(2) + " t"));
      tr.appendChild(el("td", { class: "num" }, row.energy_MWh.toFixed(2) + " MWh"));
      tr.appendChild(el("td", { class: "num" }, "$" + Math.round(row.energy_MWh * 1000 * usdPerKwh)));
      tr.appendChild(el("td", { class: "num" }, "$" + Math.round(row.rawFeedstock_USD)));
      ptbody.appendChild(tr);
    });
    var trSite = el("tr");
    trSite.appendChild(el("td", null, "On-Site Autonomous Fleet Energy (M-EARTH, M-PRESS, M-SET, M-SERVE)"));
    trSite.appendChild(el("td", { class: "num" }, "0.00 t"));
    trSite.appendChild(el("td", { class: "num" }, v2.siteRoboticAssemblyEnergy_MWh.toFixed(2) + " MWh"));
    trSite.appendChild(el("td", { class: "num" }, "$" + Math.round(v2.siteRoboticAssemblyEnergy_MWh * 1000 * usdPerKwh)));
    trSite.appendChild(el("td", { class: "num" }, "$0"));
    ptbody.appendChild(trSite);

    var atbody = document.getElementById("active-tbody");
    clearNode(atbody);
    v2.activeMepBreakdown.forEach(function (row) {
      var tr = el("tr");
      tr.appendChild(el("td", null, row.label));
      tr.appendChild(el("td", { class: "num" }, (row.mass_t * 1000).toFixed(0) + " kg"));
      tr.appendChild(el("td", { class: "num" }, row.energy_MWh.toFixed(2) + " MWh"));
      tr.appendChild(el("td", { class: "num" }, "$" + Math.round(row.energy_MWh * 1000 * usdPerKwh)));
      tr.appendChild(el("td", { class: "num" }, "$" + Math.round(row.rawFeedstock_USD)));
      atbody.appendChild(tr);
    });
  }

  // 4. Contradictions, 6-DOF Dynamics & 5 Physical Proof Rigs
  function renderVerificationTab() {
    var ctbody = document.getElementById("contradictions-tbody");
    clearNode(ctbody);
    DATA.physics.contradictionClosures.forEach(function (row) {
      var tr = el("tr");
      tr.appendChild(el("td", null, row.id));
      tr.appendChild(el("td", null, row.legacyFailure));
      tr.appendChild(el("td", null, row.v2Closure));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill " + (row.resolvedInAcmsV2 ? "ok" : "bad") },
        row.resolvedInAcmsV2 ? "CLOSED (SIM)" : "OPEN"));
      tr.appendChild(tdSt);
      ctbody.appendChild(tr);
    });

    var dtbody = document.getElementById("dynamics-tbody");
    clearNode(dtbody);
    DATA.dynamics.scenarios.forEach(function (sc) {
      var tr = el("tr");
      tr.appendChild(el("td", null, sc.scenarioId));
      tr.appendChild(el("td", null, sc.title));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill " + (sc.passed ? "ok" : "bad") }, sc.passed ? "PASS (SIM)" : "FAIL"));
      tr.appendChild(tdSt);
      dtbody.appendChild(tr);
    });

    var rigList = document.getElementById("rigs-list");
    clearNode(rigList);
    DATA.physics.physicalProofRigsRequired.forEach(function (rig) {
      rigList.appendChild(el("li", null, rig));
    });
  }

  // 5. Physical Proof Benches: Rig 1 (MANIFOLD-6S Endurance) & Rig 2B (5-deg Split Wedge + EWMA)
  function renderRigsTab() {
    var r2Model = RIGS.rig2b.adjustableWallAndHollowCore;
    var r2Wedge = r2Model.splitWedgeAdjustableWall;
    var r2Rel = r2Model.postUnloadWallReleaseEjection;
    var r2Hc = r2Model.hollowCoreAndInterlockInsertModeB;
    var r1Mech = RIGS.rig1.benchMechanics;
    var r1Cam = r1Mech.camLeverActuator;
    var r1Spill = r1Mech.dryBreakSpillBudget;
    var r1Frm = r1Mech.frameAndProofPressure;
    var trend = RIGS.rig1.enduranceWearTrend;

    var ang = Number(document.getElementById("r2-angle-slider").value);
    var mu = Number(document.getElementById("r2-mu-slider").value);
    var drift = Number(document.getElementById("r2-drift-slider").value);
    document.getElementById("r2-angle-val").textContent = ang.toFixed(1) + " deg";
    document.getElementById("r2-mu-val").textContent = mu.toFixed(2);
    document.getElementById("r2-drift-val").textContent = "+/-" + drift.toFixed(1) + "%";

    var tanA = Math.tan((ang * Math.PI) / 180.0);
    var sfLock = mu / tanA;
    var selfLocks = sfLock > 1.0;
    var fResKN = r2Wedge.residualLateralClampPerWall_N / 1000.0;
    var actCapKN = r2Rel.releaseActuatorCapacityPerWall_N / 1000.0;
    // Two-face wedge pull equilibrium: vertical bolster face (mu) + inclined ramp face (mu)
    var pullKN = Math.max(0.0, fResKN * (mu + (mu - tanA) / (1.0 + mu * tanA)));
    var breakawayKN = 1.5 * pullKN;
    var actOk = breakawayKN <= actCapKN;
    var fixed3Sig = 0.0255 + 0.1119 * drift;
    var fb3Sig = Math.sqrt(0.0255 * 0.0255 + Math.pow(0.1119 * drift * 0.362, 2));
    var nirEwma3Sig = Math.sqrt(0.0255 * 0.0255 + Math.pow(0.1119 * drift * 0.15 * 0.628, 2));
    var r2GateOk = selfLocks && actOk && nirEwma3Sig <= 0.04;
    var r2El = document.getElementById("r2-readout");
    r2El.textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] SF_lock=" + sfLock.toFixed(2) + (selfLocks ? " (SELF-LOCKING)" : " (BACKDRIVES!)") +
      " | 2-Face Pull=" + pullKN.toFixed(2) + " kN (" + breakawayKN.toFixed(1) + " kN 1.5x vs " + actCapKN.toFixed(0) +
      " kN cyl: " + (actOk ? "OK" : "OVERLOAD") + ") | NIR+EWMA 3-sigma=" +
      nirEwma3Sig.toFixed(3) + "% (" + (nirEwma3Sig * 7.5).toFixed(3) + " mm / 750 mm: " +
      (r2GateOk ? "PASS SIM" : "FAIL") + ")";

    var r2Svg = document.getElementById("rig2b-wedge-svg");
    clearNode(r2Svg);
    r2Svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    r2Svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Rig 2B 3-Sigma Dimensional Scatter Comparison (% of Block Width) vs 0.04% Gate"));
    var scaleX = 350 / 0.38;
    var x0 = 215;
    var gateX = x0 + 0.04 * scaleX;
    var bars = [
      { lbl: "Fixed Die (Uncomp.)", val: fixed3Sig, col: "#ef4444", y: 38 },
      { lbl: "Feedback-Only EWMA", val: fb3Sig, col: "#f59e0b", y: 76 },
      { lbl: "NIR FF + Laser EWMA", val: nirEwma3Sig, col: nirEwma3Sig <= 0.04 ? "#22c55e" : "#ef4444", y: 114 }
    ];
    bars.forEach(function (b) {
      var w = Math.min(355, Math.max(4, b.val * scaleX));
      r2Svg.appendChild(svgEl("text", { x: 14, y: b.y + 15, fill: "#cbd5e1", "font-size": 11, "font-family": "monospace" }, b.lbl));
      r2Svg.appendChild(svgEl("rect", { x: x0, y: b.y, width: w.toFixed(1), height: 22, rx: 3, fill: b.col }));
      r2Svg.appendChild(svgEl("text", { x: (x0 + w + 6).toFixed(1), y: b.y + 15, fill: "#ecf2f8", "font-size": 10, "font-family": "monospace" },
        b.val.toFixed(3) + "%"));
    });
    r2Svg.appendChild(svgEl("line", { x1: gateX.toFixed(1), y1: 30, x2: gateX.toFixed(1), y2: 148, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,3" }));
    r2Svg.appendChild(svgEl("text", { x: (gateX + 4).toFixed(1), y: 158, fill: "#38bdf8", "font-size": 10, "font-family": "monospace" },
      "G-R2-03 Gate: 0.040% (+/-0.06 mm bench / +/-0.30 mm full-scale)"));
    r2Svg.appendChild(svgEl("text", { x: 14, y: 178, fill: selfLocks && actOk ? "#86efac" : "#fca5a5", "font-size": 10, "font-family": "monospace" },
      "Mode B 35% Central Pin: D=" + (r2Hc.corePinMeanDiameter_m * 1000).toFixed(1) + " mm (" +
      (r2Hc.minEarthWebThickness_m * 1000).toFixed(1) + " mm web) | " +
      (r2Hc.compactionForceAt20MPa_N / 1000).toFixed(1) + " kN @ 20 MPa | 15 mm Key"));

    var cyc = Number(document.getElementById("r1-cycle-slider").value);
    var off = Number(document.getElementById("r1-offset-slider").value);
    document.getElementById("r1-cycle-val").textContent = "Cycle " + cyc.toFixed(0);
    document.getElementById("r1-offset-val").textContent = "+/-" + off.toFixed(0) + " mm";

    var wFrac = cyc / 1000.0;
    var camN = r1Cam.nominalHandleForce_N + (r1Cam.aged1000CycleHandleForce_N - r1Cam.nominalHandleForce_N) * wFrac;
    var axN = 28.0 + 2.4 * off + 14.0 * wFrac;
    var spMl = r1Spill.nominalCombinedSpill_mL + (r1Spill.worn2p5xCombinedSpill_mL - r1Spill.nominalCombinedSpill_mL) * wFrac;
    var repMm = 0.112 + 0.057 * wFrac + 0.0014 * off;
    var sscbUs = 46.0 + 14.0 * wFrac;
    var r1Ok = camN <= r1Cam.forceCeiling_N && axN <= 120.0 && spMl < r1Spill.spillCeiling_mL && repMm <= 0.20 && sscbUs < 100.0;
    document.getElementById("r1-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] Cycle " + cyc.toFixed(0) + " @ +/-" + off.toFixed(0) + " mm radial: Cam (" +
      r1Cam.camThrow_deg.toFixed(0) + " deg)=" + camN.toFixed(1) +
      " N (<=120) | Axial=" + axN.toFixed(1) + " N | Spill=" + spMl.toFixed(2) + " mL (<5.0) | 3-sig Rep=" +
      repMm.toFixed(3) + " mm (<=0.20) | SSCB=" + sscbUs.toFixed(1) + " us (<100) [" + (r1Ok ? "PASS SIM" : "WARN") + "]";

    var r1Svg = document.getElementById("rig1-wear-svg");
    clearNode(r1Svg);
    r1Svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    r1Svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Rig 1 1,000-Cycle Synthetic Wear Envelope (% of Assumed Gate Ceiling: 120 N Cam & 5.0 mL Spill)"));
    var gx0 = 56, gx1 = 608, gy0 = 36, gy1 = 150;
    r1Svg.appendChild(svgEl("rect", { x: gx0, y: gy0, width: gx1 - gx0, height: gy1 - gy0, fill: "#111922", stroke: "#2c3a49" }));
    // 100% gate ceiling line at gy0 + 12
    var yCeil = gy0 + 12;
    r1Svg.appendChild(svgEl("line", { x1: gx0, y1: yCeil, x2: gx1, y2: yCeil, stroke: "#ef4444", "stroke-width": 1.5, "stroke-dasharray": "4,3" }));
    r1Svg.appendChild(svgEl("text", { x: gx0 + 6, y: yCeil - 3, fill: "#fca5a5", "font-size": 9, "font-family": "monospace" },
      "100% Gate Ceiling (120 N Cam / 5.0 mL Spill)"));
    var camPts = [];
    var spillPts = [];
    trend.forEach(function (pt) {
      var px = gx0 + (pt.cycleNumber / 1000.0) * (gx1 - gx0);
      var yCam = gy1 - (pt.maxCamLeverForce_N / 120.0) * (gy1 - yCeil);
      var ySp = gy1 - (pt.maxSpill_mL / 5.0) * (gy1 - yCeil);
      camPts.push(px.toFixed(1) + "," + yCam.toFixed(1));
      spillPts.push(px.toFixed(1) + "," + ySp.toFixed(1));
      r1Svg.appendChild(svgEl("circle", { cx: px.toFixed(1), cy: yCam.toFixed(1), r: 3, fill: "#38bdf8" }));
      r1Svg.appendChild(svgEl("circle", { cx: px.toFixed(1), cy: ySp.toFixed(1), r: 3, fill: "#f59e0b" }));
    });
    r1Svg.appendChild(svgEl("polyline", { points: camPts.join(" "), fill: "none", stroke: "#38bdf8", "stroke-width": 2 }));
    r1Svg.appendChild(svgEl("polyline", { points: spillPts.join(" "), fill: "none", stroke: "#f59e0b", "stroke-width": 2 }));
    var curX = gx0 + wFrac * (gx1 - gx0);
    r1Svg.appendChild(svgEl("line", { x1: curX.toFixed(1), y1: gy0, x2: curX.toFixed(1), y2: gy1, stroke: "#22c55e", "stroke-width": 1.5 }));
    var t0 = trend[0], tN = trend[trend.length - 1];
    r1Svg.appendChild(svgEl("text", { x: 14, y: 170, fill: "#7dd3fc", "font-size": 10, "font-family": "monospace" },
      "Blue: Synthetic Cam (" + t0.maxCamLeverForce_N.toFixed(1) + "->" + tN.maxCamLeverForce_N.toFixed(1) +
      " N) | Amber: Spill (" + t0.maxSpill_mL.toFixed(2) + "->" + tN.maxSpill_mL.toFixed(2) + " mL) | Green: Cursor"));
    r1Svg.appendChild(svgEl("text", { x: 14, y: 184, fill: "#9eb0c3", "font-size": 9, "font-family": "monospace" },
      "HSS 80x80x6 mm Bow: " + (r1Frm.benchFrameDeflection_m * 1000).toFixed(3) + " mm | Worst Corner Cone Err: " +
      (r1Mech.alignmentConeCapture.worstCaseCornerConeError_m * 1000).toFixed(2) + " mm <= 11.0 mm"));

    var r1Tbody = document.getElementById("r1-gates-tbody");
    clearNode(r1Tbody);
    RIGS.rig1.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", { class: "num" }, g.comparison + " " + g.threshold + " " + g.unit));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.basis));
      tr.appendChild(tdSt);
      r1Tbody.appendChild(tr);
    });

    var r2Tbody = document.getElementById("r2-gates-tbody");
    clearNode(r2Tbody);
    RIGS.rig2b.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", { class: "num" }, g.comparison + " " + g.threshold + " " + g.unit));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.basis));
      tr.appendChild(tdSt);
      r2Tbody.appendChild(tr);
    });

    // Rig 3: M-SET Truss Solar Bow + 50-Trial Zero-Operator Placement Explorer
    var r3Span = Number(document.getElementById("r3-span-slider").value);
    var r3Dt = Number(document.getElementById("r3-dt-slider").value);
    document.getElementById("r3-span-val").textContent = r3Span.toFixed(0) + " m";
    document.getElementById("r3-dt-val").textContent = r3Dt.toFixed(0) + " K";
    var r3Depth = r3Span >= 18 ? 1.6 : 1.0;
    var r3PayloadKg = r3Span >= 18 ? 1250 : 1000;
    var r3Ac = 0.0013179;
    var r3Ix = 3.0 * 1.1637e-6 + 2.0 * r3Ac * Math.pow(r3Depth / 3.0, 2) + r3Ac * Math.pow(2.0 * r3Depth / 3.0, 2);
    var r3W = r3PayloadKg * 9.80665;
    var r3BendMm = (r3W * Math.pow(r3Span, 3)) / (48.0 * 200e9 * r3Ix) * 1000.0;
    var r3Diag = Math.sqrt(0.25 + 0.25 + r3Depth * r3Depth);
    var r3Sin = r3Depth / r3Diag;
    var r3ShearMm = (r3W * r3Span * r3Diag) / (4.0 * 1.0 * 200e9 * 4.5339e-4 * r3Sin * r3Sin) * 1000.0;
    var r3Ksplice = 4.0 * 200e9 * 245e-6 / 0.048;
    var r3SpliceMm = 0.25 * (1.5 * (0.25 * r3W * r3Span) / (r3Ksplice * r3Depth * r3Depth)) * r3Span * 1000.0;
    var r3LiveMm = r3BendMm + r3ShearMm + r3SpliceMm;
    var r3BowMm = (12e-6 * r3Dt * r3Span * r3Span) / (8.0 * r3Depth) * 1000.0;
    var r3CombMm = r3LiveMm + r3BowMm;
    var r3MassM = (3.0 * r3Ac + (4.0 * r3Diag + 1.0) * 4.5339e-4) * 7850.0;
    var r3Sum = RIGS.rig3.consecutive50Summary;
    var r3Grip = RIGS.rig3.benchMechanics.nonSpallingBlockGripper;
    var r3Ok = r3CombMm <= 20.0 && r3Sum.all50TrialsPass;
    document.getElementById("r3-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + r3Span.toFixed(0) + " m (h=" + r3Depth.toFixed(1) + " m, " + r3MassM.toFixed(1) +
      " kg/m): Live=" + r3LiveMm.toFixed(2) + " mm (Bend " + r3BendMm.toFixed(2) + " + Shear " + r3ShearMm.toFixed(2) +
      " + Splice " + r3SpliceMm.toFixed(3) + ") + Solar " + r3Dt.toFixed(0) + "K Bow=" + r3BowMm.toFixed(2) +
      " mm -> Open-Loop=" + r3CombMm.toFixed(2) + " mm (<=20 mm bench) | 50-Trial Max XY=" +
      r3Sum.maxSeatedXyError_mm.toFixed(4) + " mm (<=0.20) [" + (r3Ok ? "PASS SIM" : "EXCEEDS 20 mm") + "]";

    var r3Svg = document.getElementById("rig3-truss-svg");
    clearNode(r3Svg);
    r3Svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    r3Svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Rig 3 Zero-Operator Metrology Cascade (Log Error mm: Open-Loop -> <=0.20 mm Seated)"));
    var r3Stages = [
      { lbl: "Open-Loop (Live+Solar)", val: Math.max(0.2, r3CombMm), col: r3CombMm <= 20.0 ? "#f97316" : "#ef4444", y: 36 },
      { lbl: "Dual Total-Station 200Hz", val: 1.10, col: "#f59e0b", y: 72 },
      { lbl: "Local AprilTag 30Hz", val: 0.42, col: "#eab308", y: 108 },
      { lbl: "F/T Key Seat (50-Trial)", val: Math.max(0.05, r3Sum.maxSeatedXyError_mm), col: "#22c55e", y: 144 }
    ];
    var r3X0 = 220, r3Wmax = 330;
    var r3LogMin = Math.log10(0.05), r3LogMax = Math.log10(30.0);
    r3Stages.forEach(function (st) {
      var frac = (Math.log10(Math.min(30.0, Math.max(0.05, st.val))) - r3LogMin) / (r3LogMax - r3LogMin);
      var bw = Math.max(8, r3Wmax * frac);
      r3Svg.appendChild(svgEl("text", { x: 14, y: st.y + 15, fill: "#cbd5e1", "font-size": 10, "font-family": "monospace" }, st.lbl));
      r3Svg.appendChild(svgEl("rect", { x: r3X0, y: st.y, width: bw.toFixed(1), height: 22, rx: 3, fill: st.col }));
      r3Svg.appendChild(svgEl("text", { x: (r3X0 + bw + 6).toFixed(1), y: st.y + 15, fill: "#ecf2f8", "font-size": 10, "font-family": "monospace" },
        st.val.toFixed(3) + " mm"));
    });
    var r3GateX = r3X0 + r3Wmax * ((Math.log10(0.20) - r3LogMin) / (r3LogMax - r3LogMin));
    r3Svg.appendChild(svgEl("line", { x1: r3GateX.toFixed(1), y1: 30, x2: r3GateX.toFixed(1), y2: 170, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,3" }));
    r3Svg.appendChild(svgEl("text", { x: 14, y: 184, fill: "#86efac", "font-size": 9, "font-family": "monospace" },
      "Green Block Pinch: " + r3Grip.padContactStress_MPa.toFixed(4) + " MPa (<=0.20, SF " + r3Grip.greenBlockSpallSF.toFixed(1) +
      ") | Dual-Tracker Loss -> Hard SAFE_HOLD (0 Collisions)"));

    // Rig 4: M-SERVE True Side-Approach Outrigger Stability, Micro-Jetter & T10 Tow Explorer
    var r4Mass = Number(document.getElementById("r4-mass-slider").value);
    var r4Slope = Number(document.getElementById("r4-slope-slider").value);
    var r4Height = Number(document.getElementById("r4-height-slider").value);
    document.getElementById("r4-mass-val").textContent = r4Mass.toFixed(0) + " kg";
    document.getElementById("r4-slope-val").textContent = r4Slope.toFixed(1) + " deg";
    document.getElementById("r4-height-val").textContent = r4Height.toFixed(2) + " m";
    var r4Rad = r4Slope * Math.PI / 180.0;
    var r4Gcos = 9.80665 * Math.cos(r4Rad);
    var r4Gsin = 9.80665 * Math.sin(r4Rad);
    var r4Yrear = -0.21, r4Yout = 0.81, r4Ybase = -0.08, r4Ycart = 0.56;
    var r4Span = r4Yout - r4Yrear;
    var r4Tot = 220.0 + r4Mass;
    var r4Zcg = (220.0 * 0.55 + r4Mass * r4Height) / r4Tot;
    var r4Mres = r4Gcos * (220.0 * Math.max(0.0, r4Yout - r4Ybase) + r4Mass * Math.max(0.0, r4Yout - r4Ycart));
    var r4Movr = r4Gcos * (220.0 * Math.max(0.0, r4Ybase - r4Yout) + r4Mass * Math.max(0.0, r4Ycart - r4Yout)) + r4Tot * (2.5 + r4Gsin) * r4Zcg;
    var r4TipSf = r4Mres / Math.max(1e-6, r4Movr);
    var r4Rstat = r4Gcos * (220.0 * (r4Ybase - r4Yrear) + r4Mass * (r4Ycart - r4Yrear)) / r4Span;
    var r4BearMpa = (r4Rstat + r4Tot * (2.5 + r4Gsin) * r4Zcg / r4Span) / 0.020 / 1e6;
    var r4TowReq = r4Tot * (0.04 * r4Gcos + r4Gsin) * 1.5;
    var r4TowDraw = 220.0 * ((0.65 - 0.04) * r4Gcos - r4Gsin);
    var r4TowSf = r4TowDraw / Math.max(1e-6, r4TowReq);
    var r4Jet = RIGS.rig4.benchMechanics.microJetterBranchDrain;
    var r4Tow = RIGS.rig4.benchMechanics.t10StrandedTowRecovery;
    var r4Clr = RIGS.rig4.benchMechanics.spineClearancesAndAnchors;
    var r4Ok = r4TipSf >= 1.50 && r4BearMpa <= 0.50 && r4TowSf >= 2.0;
    document.getElementById("r4-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] Side-Approach (0.60 m face, +0.60 m outriggers) " + r4Mass.toFixed(0) +
      " kg @ " + r4Height.toFixed(2) + " m & " + r4Slope.toFixed(1) + " deg: Tip SF=" + r4TipSf.toFixed(2) +
      " (>=1.50) | Bearing=" + r4BearMpa.toFixed(3) + " MPa (<=0.50) | Darcy Jetter SF=" +
      r4Jet.propulsionThrustSF.toFixed(2) + " | T10 Tow SF=" + r4TowSf.toFixed(2) + " (" +
      r4Tow.totalRecoveryDuration_s.toFixed(0) + " s) [" + (r4Ok ? "PASS SIM" : "FAIL") + "]";

    var r4Svg = document.getElementById("rig4-spine-svg");
    clearNode(r4Svg);
    r4Svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    r4Svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Rig 4 Stage 5 Maintenance Margins (Safety Factors & Schedule Ratios vs 1.0x Gate)"));
    var r4Bars = [
      { lbl: "Outrigger Tip SF / 1.50", ratio: r4TipSf / 1.50, txt: "SF " + r4TipSf.toFixed(2), y: 36 },
      { lbl: "Pad Bearing 0.50 / MPa", ratio: 0.50 / Math.max(0.01, r4BearMpa), txt: r4BearMpa.toFixed(3) + " MPa", y: 72 },
      { lbl: "DN40 Jetter SF / 1.50", ratio: r4Jet.propulsionThrustSF / 1.50, txt: "SF " + r4Jet.propulsionThrustSF.toFixed(2), y: 108 },
      { lbl: "T10 Net Tow SF / 2.00", ratio: r4TowSf / 2.00, txt: "SF " + r4TowSf.toFixed(2) + " (" + r4Tow.totalRecoveryDuration_s.toFixed(0) + "s)", y: 144 }
    ];
    var r4X0 = 220, r4Scale = 95;
    r4Bars.forEach(function (b) {
      var w = Math.min(340, Math.max(8, b.ratio * r4Scale));
      r4Svg.appendChild(svgEl("text", { x: 14, y: b.y + 15, fill: "#cbd5e1", "font-size": 10, "font-family": "monospace" }, b.lbl));
      r4Svg.appendChild(svgEl("rect", { x: r4X0, y: b.y, width: w.toFixed(1), height: 22, rx: 3, fill: b.ratio >= 1.0 ? "#22c55e" : "#ef4444" }));
      r4Svg.appendChild(svgEl("text", { x: (r4X0 + w + 6).toFixed(1), y: b.y + 15, fill: "#ecf2f8", "font-size": 10, "font-family": "monospace" },
        b.txt + " (" + b.ratio.toFixed(2) + "x gate)"));
    });
    r4Svg.appendChild(svgEl("line", { x1: (r4X0 + r4Scale).toFixed(1), y1: 30, x2: (r4X0 + r4Scale).toFixed(1), y2: 170, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,3" }));
    r4Svg.appendChild(svgEl("text", { x: 14, y: 184, fill: "#7dd3fc", "font-size": 9, "font-family": "monospace" },
      "1.20 m Turn: +" + (r4Clr.turnNode120PerSideClearance_m * 1000).toFixed(1) + " mm/side | 1.50 m Side Pull: +" +
      (r4Clr.aisle150SideApproachMargin_m * 1000).toFixed(0) + " mm | Darcy Nozzle: " +
      r4Jet.effectiveNozzlePressure_MPa.toFixed(2) + " MPa"));

    var r3Tbody = document.getElementById("r3-gates-tbody");
    clearNode(r3Tbody);
    RIGS.rig3.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", null, g.target));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.status));
      tr.appendChild(tdSt);
      r3Tbody.appendChild(tr);
    });

    var r4Tbody = document.getElementById("r4-gates-tbody");
    clearNode(r4Tbody);
    RIGS.rig4.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", null, g.target));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.status));
      tr.appendChild(tdSt);
      r4Tbody.appendChild(tr);
    });

    // Rig 5: 1:1 Closed-Loop Room & Coupled 3-Pier Unbonded PT Seismic Rocking Explorer (H=2.70 m, L_u=2.90 m)
    var r5Drift = Number(document.getElementById("r5-drift-slider").value);
    var r5F0 = Number(document.getElementById("r5-f0-slider").value);
    document.getElementById("r5-drift-val").textContent = r5Drift.toFixed(2) + "%";
    document.getElementById("r5-f0-val").textContent = r5F0.toFixed(2) + " f_pu";
    var r5G = 9.80665;
    var r5WallH = 2.70;
    var r5Lu = 2.90;
    var r5Beff = 0.35 * 0.65;
    var r5ShoeLen = 0.25;
    var r5FuseNm = 60000.0;
    var r5Vdead = 0.25 * 2200.0 * r5G + 2000.0;
    var r5Ngrav = 1.50 * 0.35 * r5WallH * 0.65 * 2200.0 * r5G + 0.5 * 4.50 * 1.50 * r5Vdead;
    var r5Fp0 = r5F0 * 1860.0e6;
    var r5Apt = 2.0 * 140.0e-6;
    var r5ToeBlk = 0.85 * 20.0e6 * r5Beff;
    var r5Theta = r5Drift / 100.0;
    var r5C = 0.14, r5Fp = r5Fp0, r5Ntot = r5Ngrav + r5Fp0 * r5Apt, r5A = 0.12;
    for (var it = 0; it < 16; it++) {
      var r5Gap = Math.max(0.0, r5Theta * (0.75 - r5C));
      r5Fp = r5Fp0 + 195.0e9 * (r5Gap / r5Lu);
      r5Ntot = r5Ngrav + r5Fp * r5Apt;
      r5A = Math.min(0.85 * 1.50, r5Ntot / r5ToeBlk);
      r5C = r5A / 0.85;
    }
    var r5FpMpa = r5Fp / 1.0e6;
    var r5N0 = r5Ngrav + r5Fp0 * r5Apt;
    var r5A0 = Math.min(0.85 * 1.50, r5N0 / r5ToeBlk);
    var r5Lambda = Math.max(1.0, r5N0 * (0.75 - 0.5 * r5A0)) / r5FuseNm;
    var r5FuseMob = Math.min(1.0, r5Drift / 0.35) * r5FuseNm;
    var r5Mtot = r5Ntot * (0.75 - 0.5 * r5A) + r5FuseMob;
    var r5Vrock = r5Mtot / (0.70 * r5WallH);
    var r5SlideSf = (0.55 * r5Ntot + 220000.0) / Math.max(1.0, r5Vrock);
    var r5ToeMpa = (r5Ntot / (r5ShoeLen * r5Beff)) / 1.0e6;
    var r5Vault = RIGS.rig5.benchMechanics.funicularVaultAndTies;
    var r5Ok = r5FpMpa <= 1581.0 && r5Lambda >= 1.50 && r5ToeMpa <= 14.0 && r5C <= 0.25 * 1.50 && r5SlideSf >= 1.50;
    document.getElementById("r5-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] 3x1.50 m Coupled Piers (H=2.70 m, L_u=2.90 m) @ " + r5Drift.toFixed(2) + "% Drift (f_p0=" +
      r5F0.toFixed(2) + " f_pu): Peak PT=" + r5FpMpa.toFixed(1) + " MPa (<=1581) | Lambda_c=" +
      r5Lambda.toFixed(2) + " (>=1.50) | Toe=" + r5ToeMpa.toFixed(2) + " MPa (<=14.0) | Slide/Rock SF=" +
      r5SlideSf.toFixed(2) + " | Vault Tie SF=" + r5Vault.springingTieSF.toFixed(2) + " [" + (r5Ok ? "PASS SIM" : "FAIL") + "]";

    var r5Svg = document.getElementById("rig5-room-svg");
    clearNode(r5Svg);
    r5Svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    r5Svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Rig 5 1:1 Closed-Loop Room Seismic & Vault Margins vs 1.0x Assumed Gate"));
    var r5Bars = [
      { lbl: "PT Elastic 1581 / MPa", ratio: 1581.0 / Math.max(1.0, r5FpMpa), txt: r5FpMpa.toFixed(1) + " MPa", y: 36 },
      { lbl: "Self-Center Lambda/1.5", ratio: r5Lambda / 1.50, txt: "Lambda " + r5Lambda.toFixed(2), y: 72 },
      { lbl: "Slide/Rock SF / 1.50", ratio: r5SlideSf / 1.50, txt: "SF " + r5SlideSf.toFixed(2), y: 108 },
      { lbl: "Vault Tie SF / 2.00", ratio: r5Vault.springingTieSF / 2.00, txt: "SF " + r5Vault.springingTieSF.toFixed(2), y: 144 }
    ];
    var r5X0 = 220, r5Scale = 95;
    r5Bars.forEach(function (b) {
      var w = Math.min(340, Math.max(8, b.ratio * r5Scale));
      r5Svg.appendChild(svgEl("text", { x: 14, y: b.y + 15, fill: "#cbd5e1", "font-size": 10, "font-family": "monospace" }, b.lbl));
      r5Svg.appendChild(svgEl("rect", { x: r5X0, y: b.y, width: w.toFixed(1), height: 22, rx: 3, fill: b.ratio >= 1.0 ? "#22c55e" : "#ef4444" }));
      r5Svg.appendChild(svgEl("text", { x: (r5X0 + w + 6).toFixed(1), y: b.y + 15, fill: "#ecf2f8", "font-size": 10, "font-family": "monospace" },
        b.txt + " (" + b.ratio.toFixed(2) + "x gate)"));
    });
    r5Svg.appendChild(svgEl("line", { x1: (r5X0 + r5Scale).toFixed(1), y1: 30, x2: (r5X0 + r5Scale).toFixed(1), y2: 170, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,3" }));
    r5Svg.appendChild(svgEl("text", { x: 14, y: 184, fill: "#86efac", "font-size": 9, "font-family": "monospace" },
      "Vault Asym e=" + r5Vault.asymmetricLiveEccentricity_mm.toFixed(1) + " mm (<=41.7) | Seis Geom SF=" +
      r5Vault.seismicGeometricStabilitySF.toFixed(2) + " | 0 Demolition | Dry Recovery >=98%"));

    var r5Tbody = document.getElementById("r5-gates-tbody");
    clearNode(r5Tbody);
    RIGS.rig5.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", null, g.target));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.status));
      tr.appendChild(tdSt);
      r5Tbody.appendChild(tr);
    });

    renderRig0Panel();
  }

  var activeRig0Site = "S1_midwest_silty_loam";
  function renderRig0Panel(siteCode) {
    if (siteCode) {
      activeRig0Site = siteCode;
      var matched = RIGS.rig0.benchMechanics.siteArchetypes.filter(function (a) { return a.siteCode === activeRig0Site; })[0];
      if (matched) {
        document.getElementById("r0-slope-slider").value = String(matched.naturalSlope_deg);
      }
    }
    Array.prototype.slice.call(document.querySelectorAll(".r0-site-btn")).forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-r0-site") === activeRig0Site));
    });
    var r0Slope = Number(document.getElementById("r0-slope-slider").value);
    var r0Torque = Number(document.getElementById("r0-torque-slider").value);
    document.getElementById("r0-slope-val").textContent = r0Slope.toFixed(1) + " deg";
    document.getElementById("r0-torque-val").textContent = r0Torque.toFixed(1) + " kNm";

    var r0Mech = RIGS.rig0.benchMechanics;
    var r0Mob = r0Mech.mobilityAndRollover;
    var r0Fnd = r0Mech.helicalPileAndPlateBearing;
    var arch = r0Mech.siteArchetypes.filter(function (a) { return a.siteCode === activeRig0Site; })[0] || r0Mech.siteArchetypes[0];

    var rad = r0Slope * Math.PI / 180.0;
    var sinA = Math.sin(rad);
    var cosA = Math.cos(rad);
    var halfTrack = r0Mob.halfTrackCenter_m;
    var zCg = r0Mob.combinedCgHeight_m;
    var latG = 0.25;
    var sfStatic = sinA > 1e-6 ? (halfTrack * cosA) / (zCg * sinA) : 99.99;
    var latEff = sinA + latG * cosA;
    var normEff = Math.max(0.05, cosA - latG * sinA);
    var sfDyn = (halfTrack * normEff) / (zCg * Math.max(1e-6, latEff));

    var qUlt = 23.0 * r0Torque;
    var qAllow = 0.5 * qUlt;
    var v2Piles = Math.ceil(6343.0 / (0.90 * qAllow));
    var v2PileSf = (v2Piles * qUlt) / 6343.0;
    var v3Anchors = Math.ceil(18000.0 / (0.5 * 0.68 * qUlt));
    var torqueUtil = r0Torque / r0Fnd.gearboxStallLimit_kNm;
    var r0Ok = r0Slope <= 12.0 && sfDyn >= 1.50 && r0Torque <= r0Fnd.gearboxStallLimit_kNm && torqueUtil <= 0.85 && v2PileSf >= 2.0;

    document.getElementById("r0-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + arch.label + " (slope " + r0Slope.toFixed(1) + " deg, T=" + r0Torque.toFixed(1) +
      " kNm): Dyn SF_roll=" + sfDyn.toFixed(3) + " (>=1.50, Static " + sfStatic.toFixed(2) + ") | Helical Q_ult=" +
      qUlt.toFixed(0) + " kN (" + v2Piles + " V2 piles SF " + v2PileSf.toFixed(2) + " / " + v3Anchors +
      " V3 anchors) | Strategy: " + arch.selectedFoundationStrategy + " | LC3 " + arch.adaptedLc3Pct.toFixed(1) +
      "% | Usable " + (arch.inSituUsableFraction * 100.0).toFixed(0) + "% [" + (r0Ok ? "PASS SIM" : "SAFE_HOLD TRIP") + "]";

    var r0Svg = document.getElementById("rig0-site-svg");
    clearNode(r0Svg);
    r0Svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    r0Svg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Rig 0 M-EARTH Multi-Soil Safety & Foundation Margins vs 1.0x Assumed Gate"));
    var r0Bars = [
      { lbl: "Dyn Rollover SF / 1.50", ratio: sfDyn / 1.50, txt: "SF " + sfDyn.toFixed(2), y: 36 },
      { lbl: "Helical Pile SF / 2.00", ratio: v2PileSf / 2.00, txt: v2Piles + "p SF " + v2PileSf.toFixed(2), y: 72 },
      { lbl: "Plate Proof / 250 kPa", ratio: r0Fnd.plateProofStress_kPa / 250.0, txt: r0Fnd.plateProofStress_kPa.toFixed(1) + " kPa", y: 108 },
      { lbl: "Usable Earth / 80%", ratio: arch.inSituUsableFraction / 0.80, txt: (arch.inSituUsableFraction * 100.0).toFixed(0) + "% usable", y: 144 }
    ];
    var r0X0 = 210, r0Scale = 115;
    r0Bars.forEach(function (b) {
      var w = Math.min(340, Math.max(8, b.ratio * r0Scale));
      var okBar = b.ratio >= 1.0 && !(b.y === 36 && r0Slope > 12.0);
      r0Svg.appendChild(svgEl("text", { x: 14, y: b.y + 15, fill: "#cbd5e1", "font-size": 10, "font-family": "monospace" }, b.lbl));
      r0Svg.appendChild(svgEl("rect", { x: r0X0, y: b.y, width: w.toFixed(1), height: 22, rx: 3, fill: okBar ? "#22c55e" : "#ef4444" }));
      r0Svg.appendChild(svgEl("text", { x: (r0X0 + w + 6).toFixed(1), y: b.y + 15, fill: "#ecf2f8", "font-size": 10, "font-family": "monospace" },
        b.txt + " (" + b.ratio.toFixed(2) + "x gate)"));
    });
    r0Svg.appendChild(svgEl("line", { x1: (r0X0 + r0Scale).toFixed(1), y1: 30, x2: (r0X0 + r0Scale).toFixed(1), y2: 170, stroke: "#38bdf8", "stroke-width": 2, "stroke-dasharray": "4,3" }));
    r0Svg.appendChild(svgEl("text", { x: 14, y: 184, fill: "#86efac", "font-size": 9, "font-family": "monospace" },
      "GPR Standoff >=0.50 m | Dewater " + (arch.requiresDewatering ? "ACTIVE (2.32 L/s)" : "Idle") +
      " | Breaker " + (arch.requiresRockBreaker ? "ACTIVE (12 kW)" : "Idle") +
      " | Peat Strip " + (arch.topsoilOrganicRejectedAndStripped ? "YES (TOC 8.5%->spoil)" : "No")));

    var r0Tbody = document.getElementById("r0-gates-tbody");
    clearNode(r0Tbody);
    RIGS.rig0.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", null, g.target));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.status));
      tr.appendChild(tdSt);
      r0Tbody.appendChild(tr);
    });
  }

  var activeCellsVar = "V2";
  function renderCellsTab(vid) {
    if (vid) { activeCellsVar = vid; }
    Array.prototype.slice.call(document.querySelectorAll(".fc-var-btn")).forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-fc-variant") === activeCellsVar));
    });
    var fcMwp = Number(document.getElementById("fc-mwp-slider").value);
    var fcCents = Number(document.getElementById("fc-cents-slider").value);
    document.getElementById("fc-mwp-val").textContent = fcMwp.toFixed(1) + " MWp";
    document.getElementById("fc-cents-val").textContent = fcCents.toFixed(1) + " c/kWh";
    var hub = RIGS.cells.hubPhysics;
    var roll = hub.variantRollups[activeCellsVar];
    var v2Ref = hub.v2PrimaryReference;
    var varCells = roll.cells;
    var dailyMwh = fcMwp * 5.5;
    var solarDays = roll.hubAndSiteSolarTotal_MWh / dailyMwh;
    var cellDays = roll.bottleneckCellHours_h / 20.0;
    var effDays = Math.max(solarDays, cellDays);
    var bldgsYr = 365.0 / effDays;
    var nonSolarUsd = roll.closedLoopFloorLow_USD - roll.hubAndSiteSolarTotal_MWh * 1000.0 * 0.01;
    var closedUsd = roll.hubAndSiteSolarTotal_MWh * 1000.0 * (fcCents / 100.0) + nonSolarUsd;
    var sqft = roll.grossArea_m2 * 10.7639104;
    document.getElementById("fc-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + activeCellsVar + " (" + roll.grossArea_m2.toFixed(0) + " m^2) @ " +
      fcMwp.toFixed(1) + " MWp (" + dailyMwh.toFixed(1) + " MWh/d) & " + fcCents.toFixed(1) + " c/kWh: " +
      bldgsYr.toFixed(1) + " bldgs/yr (" + effDays.toFixed(2) + " d/bldg, bottleneck " + roll.bottleneckCellId +
      " " + roll.bottleneckCellHours_h.toFixed(1) + " h) | " + roll.iso20ftPods20tGate +
      " ISO Pods (" + roll.truckReductionFactor.toFixed(2) + "x cut) | Closed Floor $" + closedUsd.toFixed(0) +
      " ($" + (closedUsd / sqft).toFixed(2) + "/sq ft) [ENERGY CONSERVED]";

    var fcSvg = document.getElementById("cells-hub-svg");
    clearNode(fcSvg);
    fcSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    fcSvg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Stage 1-3 Five ISO 40-ft Solar Cells: Cycle Hours & Energy for " + activeCellsVar + " (" + roll.reconciledTotal_MWh.toFixed(2) + " MWh total)"));
    var fcX0 = 215, fcWmax = 300;
    var maxH = Math.max(10.0, roll.bottleneckCellHours_h);
    varCells.forEach(function (c, idx) {
      var y = 32 + idx * 28;
      var ch = c.cycleHoursPerBuilding_h;
      var ce = c.energyPerBuilding_MWh;
      var w = Math.max(8, fcWmax * (ch / maxH));
      var col = c.cellId === roll.bottleneckCellId ? "#f59e0b" : "#38bdf8";
      fcSvg.appendChild(svgEl("text", { x: 14, y: y + 14, fill: "#cbd5e1", "font-size": 10, "font-family": "monospace" },
        c.cellId + " (" + c.installedPower_MW.toFixed(2) + " MW, " + c.processTemp_C.toFixed(0) + "C)"));
      fcSvg.appendChild(svgEl("rect", { x: fcX0, y: y, width: w.toFixed(1), height: 18, rx: 3, fill: col }));
      fcSvg.appendChild(svgEl("text", { x: (fcX0 + w + 6).toFixed(1), y: y + 13, fill: "#ecf2f8", "font-size": 9, "font-family": "monospace" },
        ch.toFixed(1) + " h | " + ce.toFixed(2) + " MWh"));
    });
    fcSvg.appendChild(svgEl("text", { x: 14, y: 182, fill: "#86efac", "font-size": 9, "font-family": "monospace" },
      "Honest Boundary: 35 kg V2 OEM ICs/Compressors ($1,050) separated | C2 1450 MPa Fallback: +$" +
      (hub.v2Pt1450MPaChemistryFallback.closedLoopFloorLow_USD - v2Ref.closedLoopCostFloorBridge.closedLoopFloorLow_USD).toFixed(0)));

    var fcHead = document.getElementById("fc-cells-heading");
    if (fcHead) {
      fcHead.textContent = activeCellsVar + " (" + roll.grossArea_m2.toFixed(0) + " m^2) Five-Cell Process Summary (12.19x12.20x3.20 m Yard)";
    }
    var fcCellsTbody = document.getElementById("fc-cells-tbody");
    clearNode(fcCellsTbody);
    varCells.forEach(function (c) {
      var tr = el("tr");
      tr.appendChild(el("td", null, c.cellId));
      tr.appendChild(el("td", null, c.name));
      tr.appendChild(el("td", { class: "num" }, c.installedPower_MW.toFixed(2) + " MW"));
      tr.appendChild(el("td", { class: "num" }, c.outputMass_t.toFixed(2) + " t"));
      tr.appendChild(el("td", { class: "num" }, c.energyPerBuilding_MWh.toFixed(2) + " MWh"));
      tr.appendChild(el("td", { class: "num" }, c.cycleHoursPerBuilding_h.toFixed(1) + " h"));
      fcCellsTbody.appendChild(tr);
    });

    var fcGatesTbody = document.getElementById("fc-gates-tbody");
    clearNode(fcGatesTbody);
    RIGS.cells.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", null, g.target));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.status));
      tr.appendChild(tdSt);
      fcGatesTbody.appendChild(tr);
    });
  }

  function erlangCPWait(offered, servers) {
    var rho = offered / servers;
    if (rho >= 1.0) return 1.0;
    if (offered <= 0.0) return 0.0;
    var term = 1.0, pSum = 1.0;
    for (var k = 1; k < servers; k += 1) {
      term *= offered / k;
      pSum += term;
    }
    var tail = (term * offered / servers) / (1.0 - rho);
    return tail / (pSum + tail);
  }

  var activeFleetMode = "mode_a_commodity_pv_panels";
  function renderFleetTab(mode) {
    if (mode) { activeFleetMode = mode; }
    Array.prototype.slice.call(document.querySelectorAll(".fb-mode-btn")).forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-fb-mode") === activeFleetMode));
    });
    var allocPct = Number(document.getElementById("fb-alloc-slider").value);
    var alloc = allocPct / 100.0;
    var nMansions = Number(document.getElementById("fb-mansions-slider").value);
    document.getElementById("fb-alloc-val").textContent = allocPct.toFixed(0) + "% Rep / " + (100 - allocPct).toFixed(0) + "% Housing";
    document.getElementById("fb-mansions-val").textContent = nMansions.toFixed(0) + " mansions";

    var fb = RIGS.fleet.fleetBootstrapPhysics;
    var cl = fb.modeComparisonClosures[activeFleetMode];
    var kit = cl.combinedReplicationKit;
    var refConst = RIGS.fleet.replicationConstants;
    var solDays100 = kit.totalFabEnergy_MWh / refConst.dailySolar_MWh;
    var c2Days100 = kit.c2SteelMass_t / refConst.c2Cap_t_d;
    var c3Days100 = kit.c3AlAndGlassMass_t / refConst.c3Cap_t_d;
    var fab100 = Math.max(solDays100, c2Days100, c3Days100);
    var kitRate = alloc > 0.0 ? (alloc / fab100) : 0.0;
    var v2Rate = (refConst.dailySolar_MWh * (1.0 - alloc)) / refConst.v2Solar_MWh;

    var activeHubs = 1;
    var commQueue = [];
    var kitProg = 0.0;
    var v2Cum = 0.0;
    var pts = [{ day: 0, hubs: 1, v2: 0 }];
    var y1Hubs = 1, y1V2 = 0;
    for (var day = 1; day <= 1095; day += 1) {
      var nextQ = [];
      for (var q = 0; q < commQueue.length; q += 1) {
        if (commQueue[q] <= day) { activeHubs += 1; } else { nextQ.push(commQueue[q]); }
      }
      commQueue = nextQ;
      if (kitRate > 0.0) {
        kitProg += activeHubs * kitRate;
        while (kitProg >= 1.0) {
          kitProg -= 1.0;
          commQueue.push(day + 45);
        }
      }
      v2Cum += activeHubs * v2Rate;
      if (day === 365) { y1Hubs = activeHubs; y1V2 = Math.floor(v2Cum); }
      if (day % 90 === 0 || day === 365 || day === 730 || day === 1095) {
        pts.push({ day: day, hubs: activeHubs, v2: Math.floor(v2Cum) });
      }
    }
    var endV2 = Math.floor(v2Cum);
    var startedKits = activeHubs + commQueue.length - 1;
    var oemT = startedKits * kit.oemCoreMass_t;
    var pvMwp = startedKits * 5.0;

    // Exact Stage 5 Erlang-C calculation matching Python solve_stage5_maintenance_swarm()
    var p1D = (nMansions * 0.907) / 365.0;
    var p2D = (nMansions * 3.300) / 365.0;
    var vanHD = p1D * 1.65 + p2D * 1.015;
    var vans = Math.max(2, Math.ceil(vanHD / (12.0 * 0.45)));
    var utilPct = Math.round((vanHD / (vans * 12.0)) * 10000.0) / 100.0;
    var lamP1 = p1D / 12.0;
    var muP1 = 1.0 / 1.65;
    var pwNom = erlangCPWait(lamP1 / muP1, vans);
    var wqNom = pwNom > 0.01 ? Math.log(pwNom / 0.01) / Math.max(1e-6, vans * muP1 - lamP1) : 0.0;
    var p1SlaNom = wqNom + 0.35 + 1.15 + 0.65;
    var pwSurge = erlangCPWait((2.0 * lamP1) / muP1, vans);
    var wqSurge = pwSurge > 0.01 ? Math.log(pwSurge / 0.01) / Math.max(1e-6, vans * muP1 - 2.0 * lamP1) : 0.0;
    var p1SlaSurge = wqSurge + 0.35 + 1.15 + 0.65;

    var modeLabel = activeFleetMode === "mode_a_commodity_pv_panels" ? "Mode A (Buy PV Panels)" : "Mode B (C3 Laminated PV)";
    document.getElementById("fb-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + modeLabel + " @ " + allocPct.toFixed(0) + "% Rep (45 d comm): Hub Close=" +
      (cl.daughterHub.hubMadeNonBallastFraction * 100.0).toFixed(1) + "% | Yr1=" + y1Hubs + " hubs (" + y1V2 +
      " V2) | Yr3=" + activeHubs + " hubs (" + endV2 + " V2, OEM " + oemT.toFixed(0) + " t / " + pvMwp.toFixed(0) +
      " MWp PV) | Stage 5 (" + nMansions + " mansions): " + vans + " vans @ " + utilPct.toFixed(2) +
      "% util | P1 99th=" + p1SlaNom.toFixed(2) + " h (2x surge " + p1SlaSurge.toFixed(2) + " h <=4.0 h) | 42.7 kWh/mansion/yr ($0.64 solar + $22 wear)";

    var fbSvg = document.getElementById("fleet-ramp-svg");
    clearNode(fbSvg);
    fbSvg.appendChild(svgEl("rect", { x: 0, y: 0, width: 640, height: 190, fill: "#0c1116" }));
    fbSvg.appendChild(svgEl("text", { x: 14, y: 20, fill: "#9eb0c3", "font-size": 11, "font-family": "monospace" },
      "Causal 1,095-Day Integer-Hub Ramp (" + modeLabel + ", " + allocPct.toFixed(0) + "% Allocation, 45 d Latency)"));
    fbSvg.appendChild(svgEl("line", { x1: 52, y1: 152, x2: 612, y2: 152, stroke: "#475569", "stroke-width": 1.2 }));
    fbSvg.appendChild(svgEl("line", { x1: 52, y1: 32, x2: 52, y2: 152, stroke: "#475569", "stroke-width": 1.2 }));
    var maxLog = Math.max(1.0, Math.log10(Math.max(10, activeHubs)));
    var polyPts = pts.map(function (p) {
      var x = 52 + (p.day / 1095.0) * 550;
      var y = 152 - (Math.log10(Math.max(1, p.hubs)) / maxLog) * 112;
      return x.toFixed(1) + "," + y.toFixed(1);
    }).join(" ");
    fbSvg.appendChild(svgEl("polyline", { fill: "none", stroke: "#38bdf8", "stroke-width": 2.5, points: polyPts }));
    pts.forEach(function (p) {
      if (p.day === 0 || p.day === 365 || p.day === 730 || p.day === 1095) {
        var cx = 52 + (p.day / 1095.0) * 550;
        var cy = 152 - (Math.log10(Math.max(1, p.hubs)) / maxLog) * 112;
        fbSvg.appendChild(svgEl("circle", { cx: cx.toFixed(1), cy: cy.toFixed(1), r: 4, fill: "#f59e0b" }));
        if (p.day === 1095) {
          fbSvg.appendChild(svgEl("text", { x: (cx - 8).toFixed(1), y: (cy + 3).toFixed(1), "text-anchor": "end", fill: "#fde68a", "font-size": 9, "font-family": "monospace" },
            p.hubs + "h/" + p.v2 + "V2"));
        } else {
          fbSvg.appendChild(svgEl("text", { x: Math.max(56, cx - 10).toFixed(1), y: Math.max(36, cy - 8).toFixed(1), fill: "#fde68a", "font-size": 9, "font-family": "monospace" },
            p.hubs + "h/" + p.v2 + "V2"));
        }
      }
    });
    fbSvg.appendChild(svgEl("text", { x: 52, y: 168, fill: "#9eb0c3", "font-size": 9, "font-family": "monospace" }, "Day 0"));
    fbSvg.appendChild(svgEl("text", { x: 228, y: 168, fill: "#9eb0c3", "font-size": 9, "font-family": "monospace" }, "Yr 1 (365 d)"));
    fbSvg.appendChild(svgEl("text", { x: 410, y: 168, fill: "#9eb0c3", "font-size": 9, "font-family": "monospace" }, "Yr 2 (730 d)"));
    fbSvg.appendChild(svgEl("text", { x: 556, y: 168, fill: "#9eb0c3", "font-size": 9, "font-family": "monospace" }, "Yr 3 (1095 d)"));
    fbSvg.appendChild(svgEl("text", { x: 14, y: 184, fill: "#86efac", "font-size": 9, "font-family": "monospace" },
      "365d Hub Output: " + fb.multisite365DayStormDispatch.completedV2MansionsPerYear + " V2/yr | 0 Crucible Freezes | 0 Double-Bookings | Pods " +
      fb.multisite365DayStormDispatch.maxPodGrossMass_t.toFixed(2) + " t <= 20 t"));

    var fbCloseTbody = document.getElementById("fb-closure-tbody");
    clearNode(fbCloseTbody);
    cl.siteFleet.subsystems.concat(cl.daughterHub.subsystems).forEach(function (s) {
      var tr = el("tr");
      tr.appendChild(el("td", null, s.id));
      tr.appendChild(el("td", null, s.name));
      tr.appendChild(el("td", { class: "num" }, s.hubMadeMass_t.toFixed(2) + " t (" + (s.hubMadeFraction * 100.0).toFixed(1) + "%)"));
      tr.appendChild(el("td", { class: "num" }, s.oemCoreMass_t.toFixed(2) + " t"));
      tr.appendChild(el("td", { class: "num" }, s.hubFabEnergy_MWh.toFixed(1) + " MWh"));
      fbCloseTbody.appendChild(tr);
    });

    var fbGatesTbody = document.getElementById("fb-gates-tbody");
    clearNode(fbGatesTbody);
    RIGS.fleet.acceptanceGates.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.id));
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", null, g.target));
      var tdSt = el("td");
      tdSt.appendChild(el("span", { class: "pill warn" }, g.status));
      tr.appendChild(tdSt);
      fbGatesTbody.appendChild(tr);
    });
  }

  document.getElementById("truss-span-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("truss-depth-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("brk-speed-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("brk-grade-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("solar-cents-slider").addEventListener("input", renderEnergyTab);
  document.getElementById("r2-angle-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r2-mu-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r2-drift-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r1-cycle-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r1-offset-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r3-span-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r3-dt-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r4-mass-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r4-slope-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r4-height-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r5-drift-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r5-f0-slider").addEventListener("input", renderRigsTab);
  document.getElementById("r0-slope-slider").addEventListener("input", function () { renderRig0Panel(); });
  document.getElementById("r0-torque-slider").addEventListener("input", function () { renderRig0Panel(); });
  document.getElementById("fc-mwp-slider").addEventListener("input", function () { renderCellsTab(); });
  document.getElementById("fc-cents-slider").addEventListener("input", function () { renderCellsTab(); });
  document.getElementById("fb-alloc-slider").addEventListener("input", function () { renderFleetTab(); });
  document.getElementById("fb-mansions-slider").addEventListener("input", function () { renderFleetTab(); });
  Array.prototype.slice.call(document.querySelectorAll(".var-btn")).forEach(function (btn) {
    btn.addEventListener("click", function () { renderCompilerTab(btn.getAttribute("data-variant")); });
  });
  Array.prototype.slice.call(document.querySelectorAll(".fc-var-btn")).forEach(function (btn) {
    btn.addEventListener("click", function () { renderCellsTab(btn.getAttribute("data-fc-variant")); });
  });
  Array.prototype.slice.call(document.querySelectorAll(".r0-site-btn")).forEach(function (btn) {
    btn.addEventListener("click", function () { renderRig0Panel(btn.getAttribute("data-r0-site")); });
  });
  Array.prototype.slice.call(document.querySelectorAll(".fb-mode-btn")).forEach(function (btn) {
    btn.addEventListener("click", function () { renderFleetTab(btn.getAttribute("data-fb-mode")); });
  });

  renderMachinesTab();
  renderCompilerTab(activeVariant);
  renderEnergyTab();
  renderVerificationTab();
  renderRigsTab();
  renderCellsTab(activeCellsVar);
  renderFleetTab(activeFleetMode);
})();
""".strip()


def _build_rigs_studio_payload(precomputed_rigs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Assemble compact deterministic Rigs 0-5, Stage 1-3 Cells & Fleet Bootstrap data without altering acms-v2-suite/1."""
    pre = precomputed_rigs or {}
    r0 = pre["rig0"] if "rig0" in pre else run_acms_v2_rig0_suite()
    r1 = pre["rig1"] if "rig1" in pre else run_acms_v2_rig1_suite()
    r2 = pre["rig2"] if "rig2" in pre else run_acms_v2_rig2_suite()
    r3 = pre["rig3"] if "rig3" in pre else run_acms_v2_rig3_suite()
    r4 = pre["rig4"] if "rig4" in pre else run_acms_v2_rig4_suite()
    r5 = pre["rig5"] if "rig5" in pre else run_acms_v2_rig5_suite()
    fc = pre["cells"] if "cells" in pre else run_acms_v2_cells_suite()
    fb = pre["fleet"] if "fleet" in pre else run_acms_v2_fleet_suite()
    v2_ref = fc["hubPhysics"]["v2PrimaryReference"]
    v1_roll = fc["hubPhysics"]["variantRollups"]["V1"]
    c2_tph = next(c["throughput_t_per_h"] for c in v2_ref["cells"] if c["cellId"] == "C2")
    c3_tph = next(c["throughput_t_per_h"] for c in v2_ref["cells"] if c["cellId"] == "C3")
    return {
        "physicalValidationPerformed": False,
        "rig0": {
            "schema": r0["schema"],
            "benchMechanics": r0["benchMechanics"],
            "acceptanceGates": r0["acceptanceGates"],
            "siteAuditSummary": r0["recordAnalysis"]["siteAuditSummary"],
            "dataProvenance": r0["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecords": r0["testMatrix"]["totalAuditedRecords"],
        },
        "rig1": {
            "schema": r1["schema"],
            "benchMechanics": r1["benchMechanics"],
            "acceptanceGates": r1["acceptanceGates"],
            "enduranceWearTrend": r1["recordAnalysis"]["enduranceWearTrend"],
            "dataProvenance": r1["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecordCount": r1["testMatrix"]["totalAuditedRecordCount"],
        },
        "rig2b": {
            "schema": r2["schema"],
            "adjustableWallAndHollowCore": r2["adjustableWallAndHollowCore"],
            "ewmaClosedLoopTrim": r2["ewmaClosedLoopTrim"],
            "acceptanceGates": r2["acceptanceGates"],
            "dataProvenance": r2["recordAnalysis"]["dataProvenance"],
            "couponCount": r2["testMatrix"]["couponCount"],
        },
        "rig3": {
            "schema": r3["schema"],
            "benchMechanics": r3["benchMechanics"],
            "acceptanceGates": r3["acceptanceGates"],
            "consecutive50Summary": r3["recordAnalysis"]["consecutive50Summary"],
            "dualTrackerLossFailClosedCheck": r3["recordAnalysis"]["dualTrackerLossFailClosedCheck"],
            "dataProvenance": r3["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecords": r3["testMatrix"]["totalAuditedRecords"],
        },
        "rig4": {
            "schema": r4["schema"],
            "benchMechanics": r4["benchMechanics"],
            "acceptanceGates": r4["acceptanceGates"],
            "missionSummary": r4["recordAnalysis"]["missionSummary"],
            "dataProvenance": r4["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecords": r4["testMatrix"]["totalAuditedRecords"],
        },
        "rig5": {
            "schema": r5["schema"],
            "benchMechanics": r5["benchMechanics"],
            "acceptanceGates": r5["acceptanceGates"],
            "closedLoopSummary": r5["recordAnalysis"]["closedLoopSummary"],
            "dataProvenance": r5["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecords": r5["testMatrix"]["totalAuditedRecords"],
        },
        "cells": {
            "schema": fc["schema"],
            "hubPhysics": fc["hubPhysics"],
            "acceptanceGates": fc["acceptanceGates"],
            "cellAuditSummary": fc["recordAnalysis"]["cellAuditSummary"],
            "dataProvenance": fc["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecords": fc["testMatrix"]["totalAuditedRecords"],
        },
        "fleet": {
            "schema": fb["schema"],
            "fleetBootstrapPhysics": fb["fleetBootstrapPhysics"],
            "acceptanceGates": fb["acceptanceGates"],
            "fleetAuditSummary": fb["recordAnalysis"]["fleetAuditSummary"],
            "dataProvenance": fb["recordAnalysis"]["dataProvenance"],
            "totalAuditedRecords": fb["testMatrix"]["totalAuditedRecords"],
            "replicationConstants": {
                "dailySolar_MWh": float(v2_ref["solarHubAndThroughput"]["dailySolarGeneration_MWh"]),
                "v2Solar_MWh": float(v2_ref["energyConservationLedger"]["hubAndSiteSolarTotal_MWh"]),
                "v1Solar_MWh": float(v1_roll["hubAndSiteSolarTotal_MWh"]),
                "c2Cap_t_d": round(float(c2_tph) * 20.0, 4),
                "c3Cap_t_d": round(float(c3_tph) * 20.0, 4),
            },
        },
    }


def render_acms_v2_studio_html(
    bundle: dict[str, Any],
    out_path: Path | None = None,
    *,
    precomputed_rigs: dict[str, Any] | None = None,
) -> str:
    """Render deterministic pure-ASCII zero-CDN HTML with exact SHA-256 CSP."""
    del out_path  # Studio uses sibling docs/ relative links only (zero ../)
    data_json = safe_inline_json(bundle)
    rigs_json = safe_inline_json(_build_rigs_studio_payload(precomputed_rigs))
    style_sri = _sha256_sri(_STUDIO_CSS)
    script_sri = _sha256_sri(_STUDIO_JS)
    csp = (
        "default-src 'none'; "
        f"style-src '{style_sri}'; "
        f"script-src '{script_sri}'; "
        "img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; form-action 'none'"
    )

    if not csp.isascii() or any(ch in csp for ch in ('"', "<", ">")):
        raise ValueError("CSP directive must be safe pure ASCII without quotes or angle brackets")

    phys = bundle["physics"]
    v2_var = phys["variantThermodynamics"]["variants"]["V2"]
    v2 = v2_var["acmsV2MachineNative"]
    v1 = phys["variantThermodynamics"]["variants"]["V1"]["acmsV2MachineNative"]
    v2_comp = bundle["compiledVariants"]["V2"]
    v2_makespan_h = v2_comp["buildScheduleDag"]["criticalPathMakespan_h"]
    v2_dag_speedup = (v2_var["legacyDd03Baseline"]["estimatedBuildDuration_days"] * 24.0) / v2_makespan_h
    dyn = bundle["dynamics"]

    html_doc = f"""<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>ACMS-V2 Machine-First Autonomous Construction &amp; Maintenance Studio</title>
<style>{_STUDIO_CSS}</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <span class="eyebrow">ACMS-V2 MACHINE-FIRST ENGINEERING STUDIO | SIMULATION-ONLY R0 CONCEPT</span>
    <h1>4 Open-Hardware Super-Machines for Ultra-Low-Cost Autonomous Construction &amp; Maintenance</h1>
    <p class="sub">Personal hobby &amp; learning engineering workspace (AI-assisted analysis, evidence grades C/D only). Replaces wet 3D concrete printing and 39 fragmented machine concepts with M-EARTH, M-PRESS (20 MPa dry-pressed interlocking blocks), M-SET (self-climbing open-web truss + funicular vaults + recycled EAF PT strand), and M-SERVE (0.85x0.60 m holonomic maintainer in a 2.70x1.50 m structural service spine).</p>
    <div class="banner"><strong>Epistemic Boundary:</strong> analysisStatus=AGENT_AUTHORED_UNREVIEWED | acceptanceStatus=NOT_ASSESSED | reviewStatus=UNREVIEWED | physicalValidationPerformed=false. Zero physical prototypes built; all 12 ACMS gates and 15 BUNKER-01 gates remain unsigned/unresolved.</div>
    <nav class="nav-links" aria-label="Sibling OCE Studios">
      <a href="index.html">OCE Explorer</a>
      <a href="acms-engineering.html">ACMS-01 Alignment Studio</a>
      <a href="acms-supply-equipment.html">Supply &amp; Fleet Studio</a>
      <a href="acms-workcell.html">Workcell Replay Studio</a>
    </nav>
  </header>
  <noscript>
    <div class="panel"><strong>JavaScript Disabled:</strong> Enable JavaScript locally to explore interactive V0-V4 compiler SVGs, M-SET truss stiffness vs rejected CDPR sliders, M-EARTH 3-circuit brake fault checks, and energy/active-MEP teardown tables. Complete canonical JSON is embedded inside <code>#acms-v2-data</code> or run <code>oce acms-v2 --all --json</code>.</div>
  </noscript>

  <main id="main-content">
  <section class="kpis" aria-label="Headline Physics Metrics">
    <div class="kpi"><div class="val ok">{v2["totalEnergy_MWh"]:.1f} MWh</div><div class="lbl">600 m^2 V2 Mansion Total Energy ({v2["energyReductionFactorVsDd03"]:.1f}x cut vs 972 MWh DD03)</div></div>
    <div class="kpi"><div class="val ok">${v1["solarEnergyFloorLow_USD"]:.0f}-${v1["solarEnergyFloorHigh_USD"]:.0f}</div><div class="lbl">150 m^2 House Dedicated Solar Energy Floor (1-2 c/kWh)</div></div>
    <div class="kpi"><div class="val">${v2["solarEnergyFloorLow_USD"]:.0f}-${v2["solarEnergyFloorHigh_USD"]:.0f}</div><div class="lbl">600 m^2 Mansion Dedicated Solar Energy Floor (1-2 c/kWh)</div></div>
    <div class="kpi"><div class="val ok">{v2_makespan_h:.1f} h</div><div class="lbl">V2 Mansion 24/7 Autonomous Build DAG ({v2_dag_speedup:.1f}x faster vs 48 d DD04)</div></div>
    <div class="kpi"><div class="val ok">{phys["closedContradictionCount"]}/{phys["totalContradictionCount"]}</div><div class="lbl">Verified Contradictions Closed in ACMS-V2 (ENG-C01..10, SUP, Study 1-2)</div></div>
    <div class="kpi"><div class="val warn">{dyn["passedCount"]}/{dyn["totalCount"]} SIM</div><div class="lbl">Pure-Stdlib 6-DOF Compliant, Truss-Z, Holonomic &amp; 3-Brake Dynamics</div></div>
  </section>

  <div class="tabs" role="tablist" aria-label="ACMS-V2 Engineering Views">
    <button type="button" id="btn-tab-compiler" class="tab-btn" role="tab" aria-selected="true" aria-controls="tab-compiler" tabindex="0" data-tab="tab-compiler">1. V2 Mansion / V3 Bunker / V4 Apartment Compiler</button>
    <button type="button" id="btn-tab-machines" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-machines" tabindex="-1" data-tab="tab-machines">2. 4 Super-Machines &amp; Truss vs CDPR</button>
    <button type="button" id="btn-tab-energy" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-energy" tabindex="-1" data-tab="tab-energy">3. Energy &amp; Active-MEP Teardown</button>
    <button type="button" id="btn-tab-verify" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-verify" tabindex="-1" data-tab="tab-verify">4. 11 Contradictions, Dynamics &amp; 5 Proof Rigs</button>
    <button type="button" id="btn-tab-rigs" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-rigs" tabindex="-1" data-tab="tab-rigs">5. Physical Proof Benches: Rigs 0-5</button>
    <button type="button" id="btn-tab-cells" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-cells" tabindex="-1" data-tab="tab-cells">6. Stage 1-3 Solar Feedstock Cells</button>
    <button type="button" id="btn-tab-fleet" class="tab-btn" role="tab" aria-selected="false" aria-controls="tab-fleet" tabindex="-1" data-tab="tab-fleet">7. Self-Replication &amp; Stage 5 Fleet Swarm</button>
  </div>

  <section id="tab-compiler" class="panel tab-panel" role="tabpanel" aria-labelledby="btn-tab-compiler">
    <h2>Parametric V0-V4 Building-to-Machine Compiler (Default: V2 600 m^2 Mansion)</h2>
    <div class="variant-bar" role="group" aria-label="Select Building Variant">
      <button type="button" class="var-btn" data-variant="V0" aria-pressed="false">V0 Demo House (125 m^2)</button>
      <button type="button" class="var-btn" data-variant="V1" aria-pressed="false">V1 Repeat House (150 m^2)</button>
      <button type="button" class="var-btn" data-variant="V2" aria-pressed="true">V2 Mansion (600 m^2)</button>
      <button type="button" class="var-btn" data-variant="V3" aria-pressed="false">V3 Compression-Arch Bunker (600 m^2)</button>
      <button type="button" class="var-btn" data-variant="V4" aria-pressed="false">V4 6-Storey Climbing Apt (2,400 m^2)</button>
    </div>
    <h3 id="comp-title" aria-live="polite">V2</h3>
    <p id="comp-meta" class="sub" aria-live="polite"></p>
    <div class="grid-2">
      <div class="card">
        <h3>Funicular Compression Vault &amp; 2.70 m Structural Service Spine Cross-Section</h3>
        <svg id="compiler-section-svg" class="viz" viewBox="0 0 640 220" role="img" aria-label="Compiled structural cross-section"></svg>
      </div>
      <div class="card">
        <h3>Collision-Free Multi-Robot 24/7 Build DAG (M-EARTH, M-PRESS, M-SET, M-SERVE)</h3>
        <svg id="compiler-gantt-svg" class="viz" viewBox="0 0 640 230" role="img" aria-label="Multi-robot parallel build DAG"></svg>
      </div>
    </div>
    <p id="comp-specials" class="sub mt-12" aria-live="polite"></p>
  </section>

  <section id="tab-machines" class="panel tab-panel hidden" role="tabpanel" aria-labelledby="btn-tab-machines">
    <h2>4 Open-Hardware Super-Machines + Open-Web Truss vs Rejected CDPR</h2>
    <div class="grid-2">
      <div class="card">
        <h3>M-SET Open-Web Triangular Truss Live Stiffness Explorer</h3>
        <div class="controls">
          <label>Span: <input id="truss-span-slider" type="range" min="6" max="22" step="1" value="22"> <span id="truss-span-val">22 m</span></label>
          <label>Truss Depth: <input id="truss-depth-slider" type="range" min="0.8" max="2.0" step="0.1" value="1.6"> <span id="truss-depth-val">1.6 m</span></label>
        </div>
        <p id="truss-readout" class="sub" aria-live="polite"></p>
        <svg id="truss-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="M-SET open-web triangular truss diagram"></svg>
      </div>
      <div class="card">
        <h3>M-EARTH 3-Circuit Redundant Braking Single-Fault Explorer</h3>
        <div class="controls">
          <label>Speed: <input id="brk-speed-slider" type="range" min="0.5" max="2.5" step="0.05" value="1.67"> <span id="brk-speed-val">1.67 m/s</span></label>
          <label>Downhill Grade: <input id="brk-grade-slider" type="range" min="5" max="20" step="1" value="15"> <span id="brk-grade-val">15%</span></label>
        </div>
        <p><span id="brk-readout" class="pill ok" aria-live="polite">PASS</span></p>
        <p class="sub">2-of-3 independent spring-applied brake circuits survive any single-circuit failure at 3.50 m/s^2 (stopping from 1.67 m/s on 15% downhill in 0.980 m, inside the 1.20 m T4 limit), paired with 900 kg ROC, 45 L/min aux hydraulics, 15 kW electric PTO, helical-pile driver, and inline NIR/XRF soil-assay crusher.</p>
      </div>
    </div>
    <div class="card mt-16">
      <h3>6 New ACMS-V2 Hardware Packages (R0 Concept CAD, BOMs, Registers &amp; SI Screens)</h3>
      <table>
        <thead><tr><th scope="col">Equipment ID</th><th scope="col">Analysis</th><th scope="col" class="num">Envelope (L x W x H)</th><th scope="col">Replaces Legacy</th><th scope="col">Hardware Dir</th></tr></thead>
        <tbody id="hw-v2-tbody"></tbody>
      </table>
    </div>
  </section>

  <section id="tab-energy" class="panel tab-panel hidden" role="tabpanel" aria-labelledby="btn-tab-energy">
    <h2>First-Principles Mass, Embodied Energy &amp; Active-MEP Teardown (600 m^2 Mansion)</h2>
    <div class="controls">
      <label>Dedicated Solar Electricity Price: <input id="solar-cents-slider" type="range" min="1.0" max="4.0" step="0.5" value="1.5"> <span id="solar-cents-val">1.5 cents/kWh</span></label>
    </div>
    <p id="energy-headline" class="sub" aria-live="polite"></p>
    <div class="grid-2">
      <div class="card">
        <h3>Passive Structure, Vaults, Glazing, Piping &amp; Site Fleet ({v2["passiveMass_t"]:.1f} t | {v2["passiveTotalEnergy_MWh"]:.2f} MWh vs 972 MWh DD03)</h3>
        <table>
          <thead><tr><th scope="col">Subsystem</th><th scope="col" class="num">Mass</th><th scope="col" class="num">Energy</th><th scope="col" class="num">Solar Energy</th><th scope="col" class="num">Open-Mkt Raw*</th></tr></thead>
          <tbody id="passive-tbody"></tbody>
        </table>
      </div>
      <div class="card">
        <h3>Active MEP Core Teardown ({v2["activeMepMass_t"] * 1000:.0f} kg | {v2["activeMepEnergy_MWh"]:.2f} MWh | Excl. Optional 20 kWh LFP)</h3>
        <table>
          <thead><tr><th scope="col">Subsystem</th><th scope="col" class="num">Mass</th><th scope="col" class="num">Energy</th><th scope="col" class="num">Solar Energy</th><th scope="col" class="num">Open-Mkt Raw*</th></tr></thead>
          <tbody id="active-tbody"></tbody>
        </table>
      </div>
    </div>
    <p class="sub mt-10">*Open-market scrap/pellet/die feedstock values precede Stage 1-3 solar-powered urban-mining and containerized bulk-to-part cells closing the loop down toward pure energy cost.</p>
  </section>

  <section id="tab-verify" class="panel tab-panel hidden" role="tabpanel" aria-labelledby="btn-tab-verify">
    <h2>11-Contradiction Closure Matrix, 6-DOF Dynamics &amp; 5 Physical Proof Bench Rigs</h2>
    <div class="card">
      <h3>Programmatic Closure of All 11 Verified Contradictions</h3>
      <table>
        <thead><tr><th scope="col">ID</th><th scope="col">Legacy Wave 3 Failure</th><th scope="col">ACMS-V2 Machine-Level Closure</th><th scope="col">Status</th></tr></thead>
        <tbody id="contradictions-tbody"></tbody>
      </table>
    </div>
    <div class="grid-2 mt-16">
      <div class="card">
        <h3>Pure-Stdlib 6-DOF Contact, Truss-Z, Holonomic &amp; 3-Brake Dynamics</h3>
        <table>
          <thead><tr><th scope="col">ID</th><th scope="col">Scenario</th><th scope="col">Result</th></tr></thead>
          <tbody id="dynamics-tbody"></tbody>
        </table>
      </div>
      <div class="card">
        <h3>5 Ordered Physical Proof Bench Rigs (Grade C/D -&gt; Grade A/B Path)</h3>
        <ol id="rigs-list" class="rigs-ol"></ol>
      </div>
    </div>
  </section>

  <section id="tab-rigs" class="panel tab-panel hidden" role="tabpanel" aria-labelledby="btn-tab-rigs">
    <h2>Physical Proof Benches: Rigs 0-5 (M-EARTH Site, MANIFOLD-6S, Split-Wedge Die, M-SET Truss, M-SERVE Spine &amp; 1:1 Closed-Loop Room)</h2>
    <p class="sub">Hardware-ready concept benches (R0 OpenSCAD CAD, strict C++17 bench sequencers, deterministic SVGs, BOMs &amp; run-record analyzers). All records shown below are synthetic self-test simulations; zero physical site-prep, pressing, stacking, swapping, or endurance cycles have been run.</p>
    <div class="grid-2">
      <div class="card">
        <h3>Rig 0: M-EARTH 6-Archetype Multi-Soil Site Variability, Rollover &amp; Helical-Pile Explorer</h3>
        <div class="variant-bar" role="group" aria-label="Select Rig 0 Site Archetype">
          <button type="button" class="r0-site-btn" data-r0-site="S1_midwest_silty_loam" aria-pressed="true">S1 Loam</button>
          <button type="button" class="r0-site-btn" data-r0-site="S2_texas_expansive_clay" aria-pressed="false">S2 CH Clay</button>
          <button type="button" class="r0-site-btn" data-r0-site="S3_florida_high_wt_sand" aria-pressed="false">S3 Wet Sand</button>
          <button type="button" class="r0-site-btn" data-r0-site="S4_rocky_boulder_slope" aria-pressed="false">S4 Slope</button>
          <button type="button" class="r0-site-btn" data-r0-site="S5_southwest_caliche_hardpan" aria-pressed="false">S5 Caliche</button>
          <button type="button" class="r0-site-btn" data-r0-site="S6_pnw_wet_glacial_till_peat" aria-pressed="false">S6 Peat/Till</button>
        </div>
        <div class="controls">
          <label>Cross-Slope: <input id="r0-slope-slider" type="range" min="0.0" max="15.0" step="0.5" value="2.0"> <span id="r0-slope-val">2.0 deg</span></label>
          <label>Helical Torque: <input id="r0-torque-slider" type="range" min="8.0" max="22.0" step="0.5" value="16.0"> <span id="r0-torque-val">16.0 kNm</span></label>
        </div>
        <p id="r0-readout" class="sub" aria-live="polite"></p>
        <svg id="rig0-site-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Rig 0 M-EARTH multi-soil rollover, helical pile, and feedstock margins"></svg>
      </div>
      <div class="card">
        <h3>Rig 0 Assumed Acceptance Gates (G-R0-01..06 | 6000x4500x2800 mm Site Bay)</h3>
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col">Target</th><th scope="col">Status</th></tr></thead>
          <tbody id="r0-gates-tbody"></tbody>
        </table>
      </div>
    </div>
    <div class="grid-2 mt-16">
      <div class="card">
        <h3>Rig 2B: 5-deg Self-Locking Split Wedge &amp; NIR+EWMA Springback Explorer</h3>
        <div class="controls">
          <label>Wedge Angle: <input id="r2-angle-slider" type="range" min="3.0" max="10.0" step="0.5" value="5.0"> <span id="r2-angle-val">5.0 deg</span></label>
          <label>Wedge Friction mu: <input id="r2-mu-slider" type="range" min="0.10" max="0.25" step="0.01" value="0.14"> <span id="r2-mu-val">0.14</span></label>
          <label>Moisture Drift: <input id="r2-drift-slider" type="range" min="0.5" max="3.0" step="0.1" value="2.0"> <span id="r2-drift-val">+/-2.0%</span></label>
        </div>
        <p id="r2-readout" class="sub" aria-live="polite"></p>
        <svg id="rig2b-wedge-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Rig 2B split-wedge self-locking and EWMA scatter chart"></svg>
      </div>
      <div class="card">
        <h3>Rig 1: MANIFOLD-6S 1,000-Cycle Blind-Mate Endurance Explorer</h3>
        <div class="controls">
          <label>Endurance Cycle: <input id="r1-cycle-slider" type="range" min="1" max="1000" step="1" value="1000"> <span id="r1-cycle-val">Cycle 1000</span></label>
          <label>Injected Offset: <input id="r1-offset-slider" type="range" min="0" max="10" step="1" value="10"> <span id="r1-offset-val">+/-10 mm</span></label>
        </div>
        <p id="r1-readout" class="sub" aria-live="polite"></p>
        <svg id="rig1-wear-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Rig 1 1000-cycle wear curve for cam force and dry-break spill"></svg>
      </div>
    </div>
    <div class="grid-2 mt-16">
      <div class="card">
        <h3>Rig 3: M-SET Truss Solar Bow &amp; 50-Trial Zero-Operator Placement Explorer</h3>
        <div class="controls">
          <label>Truss Span: <input id="r3-span-slider" type="range" min="6" max="22" step="1" value="22"> <span id="r3-span-val">22 m</span></label>
          <label>Solar dT: <input id="r3-dt-slider" type="range" min="0" max="30" step="2" value="20"> <span id="r3-dt-val">20 K</span></label>
        </div>
        <p id="r3-readout" class="sub" aria-live="polite"></p>
        <svg id="rig3-truss-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Rig 3 three-stage optical and F-T zero-operator placement cascade"></svg>
      </div>
      <div class="card">
        <h3>Rig 4: M-SERVE 2.70x1.50 m Spine Mock Bay, Outrigger, Jetter &amp; T10 Explorer</h3>
        <div class="controls">
          <label>Cartridge Mass: <input id="r4-mass-slider" type="range" min="50" max="250" step="10" value="250"> <span id="r4-mass-val">250 kg</span></label>
          <label>Bay Height: <input id="r4-height-slider" type="range" min="0.40" max="1.55" step="0.05" value="1.55"> <span id="r4-height-val">1.55 m</span></label>
          <label>Floor Slope: <input id="r4-slope-slider" type="range" min="0.0" max="2.0" step="0.2" value="1.0"> <span id="r4-slope-val">1.0 deg</span></label>
        </div>
        <p id="r4-readout" class="sub" aria-live="polite"></p>
        <svg id="rig4-spine-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Rig 4 Stage 5 spine maintenance safety factors and schedule ratios"></svg>
      </div>
    </div>
    <div class="grid-2 mt-16">
      <div class="card">
        <h3>Rig 1 Assumed Acceptance Gates (G-R1-01..07 | 1200x900x1100 mm Bench)</h3>
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col" class="num">Threshold</th><th scope="col">Basis</th></tr></thead>
          <tbody id="r1-gates-tbody"></tbody>
        </table>
      </div>
      <div class="card">
        <h3>Rig 2B Assumed Acceptance Gates (G-R2-01..05 | 320x320x480 mm Die)</h3>
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col" class="num">Threshold</th><th scope="col">Basis</th></tr></thead>
          <tbody id="r2-gates-tbody"></tbody>
        </table>
      </div>
    </div>
    <div class="grid-2 mt-16">
      <div class="card">
        <h3>Rig 3 Assumed Acceptance Gates (G-R3-01..06 | 7500x3000x4200 mm Bay)</h3>
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col">Target</th><th scope="col">Status</th></tr></thead>
          <tbody id="r3-gates-tbody"></tbody>
        </table>
      </div>
      <div class="card">
        <h3>Rig 4 Assumed Acceptance Gates (G-R4-01..06 | 3600x2200x2700 mm Spine)</h3>
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col">Target</th><th scope="col">Status</th></tr></thead>
          <tbody id="r4-gates-tbody"></tbody>
        </table>
      </div>
    </div>
    <div class="grid-2 mt-16">
      <div class="card">
        <h3>Rig 5: 1:1 Closed-Loop Room, 3-Pier Unbonded PT Rocking &amp; Vault Explorer</h3>
        <div class="controls">
          <label>Cyclic Drift: <input id="r5-drift-slider" type="range" min="0.25" max="2.50" step="0.25" value="2.50"> <span id="r5-drift-val">2.50%</span></label>
          <label>Initial PT Ratio: <input id="r5-f0-slider" type="range" min="0.22" max="0.46" step="0.02" value="0.28"> <span id="r5-f0-val">0.28 f_pu</span></label>
        </div>
        <p id="r5-readout" class="sub" aria-live="polite"></p>
        <svg id="rig5-room-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Rig 5 coupled 3-pier unbonded PT seismic and funicular vault margins"></svg>
      </div>
      <div class="card">
        <h3>Rig 5 Assumed Acceptance Gates (G-R5-01..06 | 6000x4500x3800 mm Room)</h3>
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col">Target</th><th scope="col">Status</th></tr></thead>
          <tbody id="r5-gates-tbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section id="tab-cells" class="panel tab-panel hidden" role="tabpanel" aria-labelledby="btn-tab-cells">
    <h2>Stage 1-3 Containerized Solar Feedstock-to-Part Micro-Factory Cells (5x ISO 40-ft Hub + Stage 2/3 Pods)</h2>
    <p class="sub">First-principles SI mass, thermodynamic energy conservation (0.001 MWh closure vs ACMS-V2 physics), dedicated solar hub Takt sizing, and honest compact OEM sub-component boundary (~35 kg/mansion). Zero mortgage/CapEx fluff; simulation-only R0 concept.</p>
    <div class="variant-bar" role="group" aria-label="Select Feedstock Hub Variant">
      <button type="button" class="fc-var-btn" data-fc-variant="V0" aria-pressed="false">V0 House (125 m^2)</button>
      <button type="button" class="fc-var-btn" data-fc-variant="V1" aria-pressed="false">V1 House (150 m^2)</button>
      <button type="button" class="fc-var-btn" data-fc-variant="V2" aria-pressed="true">V2 Mansion (600 m^2)</button>
      <button type="button" class="fc-var-btn" data-fc-variant="V3" aria-pressed="false">V3 Bunker (600 m^2)</button>
      <button type="button" class="fc-var-btn" data-fc-variant="V4" aria-pressed="false">V4 6-Storey Apt (2,400 m^2)</button>
    </div>
    <div class="controls">
      <label>Dedicated Solar PV Array: <input id="fc-mwp-slider" type="range" min="2.0" max="10.0" step="0.5" value="5.0"> <span id="fc-mwp-val">5.0 MWp</span></label>
      <label>Dedicated Solar Price: <input id="fc-cents-slider" type="range" min="1.0" max="4.0" step="0.5" value="1.0"> <span id="fc-cents-val">1.0 c/kWh</span></label>
    </div>
    <p id="fc-readout" class="sub" aria-live="polite"></p>
    <div class="grid-2">
      <div class="card">
        <h3>Five ISO 40-ft Solar Cells: Cycle Hours &amp; Energy Balance</h3>
        <svg id="cells-hub-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Stage 1-3 five ISO 40-ft solar feedstock cells cycle hours and energy"></svg>
      </div>
      <div class="card">
        <h3 id="fc-cells-heading">V2 Mansion (600 m^2) Five-Cell Process Summary (12.19x12.20x3.20 m Yard)</h3>
        <table>
          <thead><tr><th scope="col">Cell</th><th scope="col">Process Scope</th><th scope="col" class="num">Power</th><th scope="col" class="num">Mass</th><th scope="col" class="num">Energy</th><th scope="col" class="num">Hours</th></tr></thead>
          <tbody id="fc-cells-tbody"></tbody>
        </table>
      </div>
    </div>
    <div class="card mt-16">
      <h3>Stage 1-3 Feedstock Cells Assumed Acceptance Gates (G-FC-01..06)</h3>
      <table>
        <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col">Target</th><th scope="col">Status</th></tr></thead>
        <tbody id="fc-gates-tbody"></tbody>
      </table>
    </div>
  </section>

  <section id="tab-fleet" class="panel tab-panel hidden" role="tabpanel" aria-labelledby="btn-tab-fleet">
    <h2>Exponential Self-Replication, 365-Day Storm Dispatch &amp; Stage 5 Lifelong Maintenance Swarm</h2>
    <p class="sub">Causal 1,095-day integer-hub doubling respecting solar, Cell C2/C3 takt, and 45-day site commissioning latency, plus 365-day seasonal solar / 4-day blackout multi-site dispatch and Stage 5 roving M-SERVE maintenance across 100-5,000 occupied 600 m^2 mansions. Zero CapEx/mortgage fluff; simulation-only R0 concept.</p>
    <div class="variant-bar" role="group" aria-label="Select PV Self-Replication Mode">
      <button type="button" class="fb-mode-btn" data-fb-mode="mode_a_commodity_pv_panels" aria-pressed="true">Mode A: Buy 222 t Commodity PV Panels (45.5% Hub)</button>
      <button type="button" class="fb-mode-btn" data-fb-mode="mode_b_c3_laminated_pv" aria-pressed="false">Mode B: Laminate 12 t Raw Si Cells in C3 (90.5% Hub)</button>
    </div>
    <div class="controls">
      <label>Replication Allocation: <input id="fb-alloc-slider" type="range" min="10" max="75" step="5" value="25"> <span id="fb-alloc-val">25% Rep / 75% Housing</span></label>
      <label>Stage 5 Occupied Mansions: <input id="fb-mansions-slider" type="range" min="100" max="5000" step="100" value="1000"> <span id="fb-mansions-val">1000 mansions</span></label>
    </div>
    <p id="fb-readout" class="sub" aria-live="polite"></p>
    <div class="grid-2">
      <div class="card">
        <h3>Causal 1,095-Day Hub &amp; V2 Mansion Growth Curve (Log-Hub Scale)</h3>
        <svg id="fleet-ramp-svg" class="viz" viewBox="0 0 640 190" role="img" aria-label="Causal 3-year self-replication hub and V2 mansion growth curve"></svg>
      </div>
      <div class="card">
        <h3>Machine-Makes-Machine Mass &amp; Energy Closure (Site Crew + Daughter Hub)</h3>
        <table>
          <thead><tr><th scope="col">ID</th><th scope="col">Subsystem</th><th scope="col" class="num">Hub-Made</th><th scope="col" class="num">OEM Core</th><th scope="col" class="num">Energy</th></tr></thead>
          <tbody id="fb-closure-tbody"></tbody>
        </table>
      </div>
    </div>
    <div class="card mt-16">
      <h3>Fleet Bootstrap &amp; Stage 5 Swarm Assumed Acceptance Gates (G-FB-01..06 | 16000x12200x3400 mm Yard)</h3>
      <table>
        <thead><tr><th scope="col">Gate</th><th scope="col">Metric</th><th scope="col">Target</th><th scope="col">Status</th></tr></thead>
        <tbody id="fb-gates-tbody"></tbody>
      </table>
    </div>
  </section>
  </main>

  <footer>Generated deterministically via <code>oce acms-v2 --studio</code> | Pure Python stdlib | Zero external CDNs | Exact SHA-256 CSP | Simulation-Only Concept</footer>
</div>
<script id="acms-v2-data" type="application/json">{data_json}</script>
<script id="acms-v2-rigs" type="application/json">{rigs_json}</script>
<script>{_STUDIO_JS}</script>
</body>
</html>
"""
    if not html_doc.isascii():
        raise ValueError("rendered ACMS-V2 studio HTML must be pure ASCII")
    return html_doc


def write_acms_v2_studio_html(root: Path, bundle: dict[str, Any] | None = None) -> tuple[Path, dict[str, Any]]:
    payload = bundle if bundle is not None else build_acms_v2_suite_bundle()
    out_path = root / ACMS_V2_HTML_REL
    html_text = render_acms_v2_studio_html(payload, out_path)
    written = atomic_write_bytes(out_path, html_text.encode("ascii"), root=root)
    return written, payload


__all__ = [
    "ACMS_V2_HTML_REL",
    "ACMS_V2_SUITE_SCHEMA",
    "build_acms_v2_suite_bundle",
    "render_acms_v2_studio_html",
    "serialize_acms_v2_bundle_json",
    "write_acms_v2_studio_html",
]

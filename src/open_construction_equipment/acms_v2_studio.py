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
.var-btn {
  background: var(--panel-alt);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 7px 12px;
  font-size: 13px;
  font-family: var(--mono);
  cursor: pointer;
}
.var-btn[aria-pressed="true"] { background: var(--accent2); color: #0a0f14; border-color: var(--accent2); font-weight: 700; }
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
    var mColors = { "M-EARTH": "#eab308", "M-PRESS": "#38bdf8", "M-SET": "#f97316", "M-SERVE": "#22c55e" };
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

  document.getElementById("truss-span-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("truss-depth-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("brk-speed-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("brk-grade-slider").addEventListener("input", renderMachinesTab);
  document.getElementById("solar-cents-slider").addEventListener("input", renderEnergyTab);
  Array.prototype.slice.call(document.querySelectorAll(".var-btn")).forEach(function (btn) {
    btn.addEventListener("click", function () { renderCompilerTab(btn.getAttribute("data-variant")); });
  });

  renderMachinesTab();
  renderCompilerTab(activeVariant);
  renderEnergyTab();
  renderVerificationTab();
})();
""".strip()


def render_acms_v2_studio_html(bundle: dict[str, Any], out_path: Path | None = None) -> str:
    """Render deterministic pure-ASCII zero-CDN HTML with exact SHA-256 CSP."""
    del out_path  # Studio uses sibling docs/ relative links only (zero ../)
    data_json = safe_inline_json(bundle)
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
  </main>

  <footer>Generated deterministically via <code>oce acms-v2 --studio</code> | Pure Python stdlib | Zero external CDNs | Exact SHA-256 CSP | Simulation-Only Concept</footer>
</div>
<script id="acms-v2-data" type="application/json">{data_json}</script>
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

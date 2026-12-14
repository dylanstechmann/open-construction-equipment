# SPDX-License-Identifier: Apache-2.0
"""Render the ACMS-01 workcell replay and corpus as one offline HTML file.

The inline viewer consumes the same trace as the CLI. Corpus links and tables
remain available without JavaScript, and displayed ledger values stay derived
from the parsed CSV.
"""

from __future__ import annotations

import base64
from decimal import Decimal
import hashlib
from pathlib import Path

from . import acms_room as room
from .acms_corpus import CheckReport, Corpus, INTERFACE_HEADER, _check_corpus_with_loaded, discover_root
from .acms_io import (
    atomic_write_bytes,
    docs_href,
    escape_ascii_html,
    html_mismatch_detail,
    safe_inline_json,
    validate_html_out_path,
)
from .acms_workcell import SCENARIOS, replay

WORKCELL_HTML_REL = "docs/acms-workcell.html"
SITE_REL = WORKCELL_HTML_REL

STYLE = r"""
:root {
  --paper: #f6f3ea;
  --ink: #20251f;
  --muted: #5c6359;
  --rule: #c9c3b2;
  --wash: #ece7d8;
  --accent: #9b3a24;
  --green: #2d5941;
  --amber: #7d5a12;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  --serif: Georgia, "Times New Roman", Times, serif;
  --sans: "Segoe UI", Helvetica, Arial, sans-serif;
}
* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); }
body {
  margin: 0;
  font: 16px/1.55 var(--sans);
  -webkit-text-size-adjust: 100%;
}
.skip {
  position: absolute;
  left: -9999px;
  top: 0;
  background: var(--ink);
  color: var(--paper);
  padding: .5rem .75rem;
}
.skip:focus { left: .5rem; top: .5rem; z-index: 10; }
.mast, main, footer { max-width: 1120px; margin: 0 auto; padding: 0 1.25rem; }
.mast { padding-top: 2.6rem; }
.eyebrow {
  margin: 0 0 .85rem;
  font: 700 .72rem/1.2 var(--sans);
  letter-spacing: .16em;
  text-transform: uppercase;
  color: var(--accent);
}
h1 {
  margin: 0;
  font: 400 clamp(2rem, 5vw, 3.6rem)/1.02 var(--serif);
  letter-spacing: -.02em;
  max-width: 18ch;
}
.dek {
  max-width: 68ch;
  margin: 1rem 0 0;
  color: var(--muted);
  font-size: 1.02rem;
}
.meta {
  margin: 1.1rem 0 0;
  padding-bottom: 1.4rem;
  border-bottom: 3px double var(--ink);
  color: var(--muted);
  font: .78rem/1.4 var(--mono);
  overflow-wrap: anywhere;
}
.warning {
  max-width: 1120px;
  margin: 1.4rem auto 0;
  padding: .9rem 1.25rem;
  border-top: 2px solid var(--accent);
  border-bottom: 2px solid var(--accent);
  background: #f2e6dc;
  font-size: .95rem;
}
.warning strong { color: var(--accent); }
main { padding-bottom: 3rem; }
section { margin-top: 2.7rem; }
h2 {
  margin: 0 0 .85rem;
  padding-bottom: .35rem;
  border-bottom: 1px solid var(--rule);
  font: 400 1.55rem/1.2 var(--serif);
}
h2 .num { color: var(--accent); font: .82rem/1 var(--mono); margin-right: .55rem; }
h3 { margin: 1.5rem 0 .5rem; font: 700 .95rem/1.3 var(--sans); }
p { max-width: 78ch; }
.lede { color: var(--muted); }
.figures {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin: 1.2rem 0 1.4rem;
  border-top: 1px solid var(--ink);
  border-bottom: 1px solid var(--ink);
}
.figure { padding: .85rem 1rem .9rem; border-left: 1px solid var(--rule); }
.figure:first-child { border-left: 0; padding-left: 0; }
.figure .num { display: block; font: 400 1.9rem/1.05 var(--serif); }
.figure .num small { font: .75rem/1 var(--mono); color: var(--muted); }
.figure .cap { display: block; margin-top: .3rem; color: var(--muted); font-size: .78rem; }
.bad { color: var(--accent); }
.good { color: var(--green); }
.warn { color: var(--amber); }
.table-wrap { width: 100%; overflow-x: auto; border: 1px solid var(--rule); }
table { width: 100%; border-collapse: collapse; background: #fbf9f3; font-size: .82rem; }
caption { caption-side: top; text-align: left; padding: .55rem .7rem; color: var(--muted); font-size: .78rem; border-bottom: 1px solid var(--rule); }
th, td { padding: .45rem .6rem; border-bottom: 1px solid var(--rule); vertical-align: top; text-align: left; }
thead th { position: sticky; top: 0; background: var(--wash); font-size: .72rem; letter-spacing: .04em; text-transform: uppercase; }
tbody tr:nth-child(even) { background: #f4f0e5; }
tbody tr:last-child td { border-bottom: 0; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.mono, code { font-family: var(--mono); font-size: .78em; overflow-wrap: anywhere; }
td.id { font-family: var(--mono); white-space: nowrap; }
.pill { display: inline-block; padding: .06rem .42rem; border: 1px solid currentColor; border-radius: 999px; font: 700 .68rem/1.45 var(--mono); text-transform: uppercase; letter-spacing: .04em; }
.pill.unsigned { color: var(--accent); }
.pill.signed { color: var(--green); }
.pill.superseded { color: var(--amber); }
.pill.withdrawn { color: var(--muted); }
.pill.met { color: var(--green); }
.pill.partly { color: var(--amber); }
.pill.not-met { color: var(--accent); }
.links { columns: 2; column-gap: 2.5rem; padding-left: 1.1rem; }
.links li { break-inside: avoid; margin: .28rem 0; }
a { color: var(--accent); text-underline-offset: .14em; }
a:hover { text-decoration-thickness: 2px; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.note { padding: .7rem .8rem; border-left: 3px solid var(--accent); background: var(--wash); font-size: .86rem; }
.paths { font: .78rem/1.6 var(--mono); padding-left: 1.2rem; }
footer { margin-top: 1rem; padding-top: .9rem; padding-bottom: 2.5rem; border-top: 1px solid var(--rule); color: var(--muted); font-size: .76rem; }
footer a { color: inherit; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; transition: none !important; animation: none !important; }
}
@media (max-width: 780px) {
  .figures { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .figure:nth-child(3) { border-left: 0; padding-left: 0; }
  .links { columns: 1; }
}
@media print {
  .skip, script { display: none; }
  body { background: #fff; font-size: 10pt; }
  .table-wrap { overflow: visible; }
  thead th { position: static; }
  a { color: inherit; text-decoration: none; }
}
"""

WORKCELL_STYLE = r"""
.mast h1 {
  max-width: 21ch;
  font-size: clamp(2.5rem, 6.6vw, 5.5rem);
  line-height: .97;
  letter-spacing: -.046em;
}
.mast-nav {
  display: flex;
  flex-wrap: wrap;
  gap: .4rem 1.4rem;
  margin-top: 1.4rem;
  padding-bottom: 1rem;
  border-bottom: 1px solid var(--rule);
  font: 700 .84rem/1.45 var(--sans);
}
.workcell {
  --panel: #151e27;
  --line: #394957;
  --light: #e9f1f4;
  --aqua: #8dd8d3;
  scroll-margin-top: 1rem;
  margin-top: 1.55rem;
  color: var(--light);
  background: var(--panel);
  border: 1px solid var(--line);
}
.workcell [hidden] { display: none; }
.workcell-head {
  display: flex;
  justify-content: space-between;
  align-items: end;
  gap: 1.15rem;
  flex-wrap: wrap;
  padding: 1.15rem 1.35rem;
  border-bottom: 1px solid var(--line);
}
.workcell-head .eyebrow { margin-bottom: .35rem; color: var(--aqua); }
.workcell h2 { margin: 0; padding: 0; border: 0; font-size: 2rem; }
.workcell-inputs, .workcell-views {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: .35rem;
}
.workcell-inputs { gap: .6rem; max-width: 100%; min-width: 0; }
.workcell-inputs label, .workcell-controls output, .workcell-decisions label {
  color: #beccd4;
  font: .76rem/1.3 var(--mono);
}
.workcell button, .workcell select {
  min-height: 2.75rem;
  padding: .35rem .65rem;
  border: 1px solid #536373;
  border-radius: .2rem;
  color: var(--light);
  background: #222e3a;
  font: 650 .81rem/1.2 var(--sans);
  cursor: pointer;
}
.workcell select { max-width: 100%; min-width: 0; }
.workcell button:hover:not(:disabled), .workcell select:hover { border-color: var(--aqua); }
.workcell button[aria-pressed="true"], :is(#workcell-play, #room-assembly-play) {
  border-color: var(--aqua);
  background: var(--aqua);
  color: #14282c;
}
.workcell button:disabled { opacity: .43; cursor: default; }
.workcell :focus-visible { outline: 2px solid #fff; outline-offset: 3px; }
.workcell-layout { display: grid; grid-template-columns: minmax(0, 1fr) minmax(240px, 29%); }
.workcell-figure {
  min-width: 0;
  margin: 0;
  background: radial-gradient(ellipse at 57% 42%, #253747, #101922 82%);
  border-right: 1px solid var(--line);
}
:is(#workcell-canvas, #room-assembly-canvas) { display: block; width: 100%; aspect-ratio: 1.87; }
.workcell-figure figcaption {
  padding: .7rem 1.1rem;
  color: #c5d0d8;
  border-top: 1px solid var(--line);
  font-size: .77rem;
}
.workcell-figure figcaption a { color: var(--aqua); white-space: nowrap; }
.workcell-motion {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) 3.4rem;
  align-items: center;
  gap: .65rem;
  padding: .65rem 1.1rem;
  border-top: 1px solid var(--line);
  color: #c5d0d8;
  font: .73rem/1.3 var(--mono);
}
.workcell-motion input { width: 100%; min-width: 0; margin: 0; accent-color: var(--aqua); }
.workcell-motion output { text-align: right; }
.workcell-state { min-width: 0; padding: 1.15rem 1.25rem; }
.workcell-current { min-height: 8.6rem; }
.workcell-current p:first-child {
  margin: 0 0 .45rem;
  color: var(--aqua);
  font: 650 .75rem/1.3 var(--mono);
  text-transform: uppercase;
  letter-spacing: .06em;
}
.workcell[data-held="true"] :is(#workcell-stage, #room-assembly-stage) { color: #ffa48f; }
.workcell-current h3 { margin: 0; font: 400 1.5rem/1.15 var(--serif); }
.workcell-current p:last-child { margin: .5rem 0 0; color: #c5d0d8; font-size: .84rem; }
.workcell-state dl { margin: 1rem 0 0; }
.workcell-state dl div {
  display: grid;
  grid-template-columns: minmax(5.25rem, 1fr) minmax(0, 1.4fr);
  gap: .45rem;
  padding: .45rem 0;
  border-top: 1px solid var(--line);
  font: .75rem/1.4 var(--mono);
}
.workcell-state dt { color: #afbdc7; }
.workcell-state dd { margin: 0; }
.workcell[data-held="true"] :is(#workcell-clearance, #room-assembly-clearance) { color: #ffa48f; }
:is(#workcell-zone, #room-assembly-zone)[data-status="reserved"] { color: #cac8fa; }
:is(#workcell-zone, #room-assembly-zone)[data-status="quarantined"] { color: #ffa48f; }
.workcell-decisions {
  display: grid;
  grid-template-columns: max-content minmax(0, 26rem);
  align-items: center;
  gap: .65rem;
  padding: .6rem 1.35rem;
  border-top: 1px solid var(--line);
}
.workcell-decisions select { min-width: 0; }
.workcell-controls {
  display: grid;
  grid-template-columns: 5rem 2.75rem 2.75rem minmax(0, 1fr) 4.5rem;
  align-items: center;
  gap: .5rem;
  padding: .65rem 1.35rem;
  border-top: 1px solid var(--line);
}
.workcell-controls input { width: 100%; min-width: 0; margin: 0; accent-color: var(--aqua); }
.workcell-controls output { text-align: right; }
.workcell-legend {
  display: flex;
  flex-wrap: wrap;
  gap: .45rem 1rem;
  margin: 0;
  padding: .55rem 1.35rem .75rem;
  list-style: none;
  border-top: 1px solid var(--line);
  color: #c5d0d8;
  font: .74rem/1.35 var(--mono);
}
.workcell-legend li::before {
  display: inline-block;
  width: .57rem;
  height: .57rem;
  margin-right: .35rem;
  background: var(--swatch);
  content: "";
}
.workcell noscript p { margin: .75rem 1.1rem; }
.workcell noscript a { color: var(--aqua); }
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  clip-path: inset(50%);
  overflow: hidden;
  white-space: nowrap;
}
@media (max-width: 780px) {
  .workcell-layout { grid-template-columns: minmax(0, 1fr); }
  .workcell-figure { border-right: 0; border-bottom: 1px solid var(--line); }
  .workcell-current { min-height: 0; }
}
@media (max-width: 480px) {
  .mast, main, footer { padding-inline: .85rem; }
  .workcell-head, .workcell-state, .workcell-controls, .workcell-decisions, .workcell-legend { padding-inline: .8rem; }
  :is(#workcell-canvas, #room-assembly-canvas) { aspect-ratio: 1.45; }
  .workcell-decisions { grid-template-columns: minmax(0, 1fr); gap: .35rem; }
  .workcell-controls { grid-template-columns: 3.65rem 2.75rem 2.75rem minmax(0, 1fr) 3.2rem; gap: .3rem; }
}
@media print {
  .workcell { color: #20251f; background: #fff; border-color: #999; }
  .workcell-head .eyebrow,
  .workcell-current p:first-child,
  .workcell-current p:last-child,
  .workcell-state dt,
  .workcell-state dd,
  .workcell-legend,
  .workcell-figure figcaption,
  .workcell-figure figcaption a,
  .workcell noscript a,
  .workcell[data-held="true"] :is(#workcell-stage, #room-assembly-stage, #workcell-clearance, #room-assembly-clearance),
  :is(#workcell-zone, #room-assembly-zone)[data-status] { color: #20251f; }
  .workcell-figure { background: #fff; border-color: #999; }
  .workcell-controls, .workcell-inputs, .workcell-decisions, .workcell-motion, noscript { display: none; }
}
"""

WORKCELL_SCRIPT = r"""
function mountReplay(id, scenarios, room) {
  const host = document.getElementById(id);
  const ui = name => document.getElementById(id + "-" + name);
  const canvas = ui("canvas");
  const ctx = canvas.getContext("2d");
  const studyName = room ? "Room assembly" : "Service-bay";
  const scenario = ui("scenario");
  const timeline = ui("timeline");
  const poseSlider = ui("pose");
  const play = ui("play");
  const prev = ui("prev");
  const next = ui("next");
  const decision = ui("decision");
  const buttons = host.querySelectorAll("[data-view]");
  const currentRegion = typeof host.querySelector === "function" ? host.querySelector(".workcell-current") : null;
  let trace = scenarios[scenario.value];
  let step = 0;
  let poseIndex = 0;
  let view = "cutaway";
  let timer = null;
  let resizeRaf = 0;
  function prefersReducedMotion() {
    return Boolean(
      typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }
  const zoneLabel = {
    available: "Available", reserved: "Reserved", quarantined: "Quarantined",
    "reset-required": "Reset required", "rearm-required": "Rearm required",
  };

  function draw() {
    if (!ctx) return;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const dpr = window.devicePixelRatio || 1;
    const pixelW = Math.round(width * dpr);
    const pixelH = Math.round(height * dpr);
    if (canvas.width !== pixelW || canvas.height !== pixelH) {
      canvas.width = pixelW;
      canvas.height = pixelH;
    }
    if (typeof ctx.setTransform === "function") {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    } else {
      ctx.scale(dpr, dpr);
    }
    if (typeof ctx.clearRect === "function") {
      ctx.clearRect(0, 0, width, height);
    }

    const scene = trace.scene;
    const frame = trace.frames[step];
    const plan = view === "plan";
    const bayDetail = view === "bay";
    const preview = frame.motion?.poses[poseIndex] || {};
    const check = frame.check;
    const project = ([x, y, z]) => plan ? [x, -y] : [x + .58 * y, .33 * x - .59 * y - 1.25 * z];
    const visibleBounds = room ? [...scene.static, {xyz: scene.view_center_m, size: [8.4, 4.6, 2.8]}] : bayDetail ? [{xyz: [scene.rack_center[0], 3.85, .68], size: [2.8, 3.2, 1.4]}] : scene.static;
    const corners = visibleBounds.flatMap(({xyz: [x, y, z], size: [sx, sy, sz]}) => {
      const points = [];
      for (const dx of [-sx / 2, sx / 2]) {
        for (const dy of [-sy / 2, sy / 2]) {
          for (const dz of [-sz / 2, sz / 2]) points.push(project([x + dx, y + dy, z + dz]));
        }
      }
      return points;
    });
    const minX = Math.min(...corners.map(point => point[0]));
    const maxX = Math.max(...corners.map(point => point[0]));
    const minY = Math.min(...corners.map(point => point[1]));
    const maxY = Math.max(...corners.map(point => point[1]));
    const scale = Math.min((width - 30) / (maxX - minX), (height - 45) / (maxY - minY));
    const screen = point => {
      const [x, y] = project(point);
      return [width / 2 + scale * (x - (minX + maxX) / 2), height / 2 + scale * (y - (minY + maxY) / 2)];
    };

    function polygon(points, fill, stroke) {
      ctx.beginPath();
      points.forEach((point, index) => {
        const [x, y] = screen(point);
        if (index === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      if (fill) {
        ctx.closePath();
        ctx.fillStyle = fill;
        ctx.fill();
      }
      ctx.strokeStyle = stroke;
      ctx.stroke();
    }

    function box(node) {
      const [x, y, z] = node.xyz;
      const [a, b, c] = node.size.map(length => length / 2);
      const yaw = (node.yaw_deg || 0) * Math.PI / 180;
      const cos = Math.cos(yaw);
      const sin = Math.sin(yaw);
      const low = [[-a, -b], [a, -b], [a, b], [-a, b]].map(([dx, dy]) => [
        x + dx * cos - dy * sin, y + dx * sin + dy * cos, z - c,
      ]);
      const high = low.map(([px, py]) => [px, py, z+c]);
      const color = scene.palette[node.material];
      if (!plan) {
        for (let i = 0; i < 4; i++) {
          const j = (i + 1) % 4;
          if (project(low[i])[0] < project(low[j])[0]) {
            polygon([low[i], low[j], high[j], high[i]], color + (i % 2 ? "76" : "b0"), "#0d151fb0");
          }
        }
      }
      polygon(high, color, "#0d151f95");
    }

    ctx.lineWidth = 1;
    for (const item of scene.static.slice(0, 2)) box(item);
    if (room) {
      for (let x = 0; x <= 6; x++) polygon([[x, -.23, .037], [x, 4.62, .037]], null, "#bacddd28");
      for (let y = 0; y <= 4; y++) polygon([[-.48, y, .037], [6.48, y, .037]], null, "#bacddd28");
    } else {
      for (let x = 0; x < 13; x++) polygon([[x, -.48, .034], [x, 7.48, .034]], null, "#bacddd28");
      for (let y = 0; y < 8; y++) polygon([[-.98, y, .034], [12.98, y, .034]], null, "#bacddd28");
    }

    if (plan && scene.coordination_zone) {
      const outline = scene.coordination_zone.outline_m;
      const quarantined = frame.coordination.status === "quarantined";
      const tint = quarantined ? "#ff826b" : "#a9a7f0";
      ctx.lineWidth = 1.5;
      ctx.setLineDash([9, 3, 2, 3]);
      polygon(outline, tint + (quarantined ? "2e" : "20"), tint);
      ctx.setLineDash([]);
    }

    const routeColor = frame.held ? scene.palette.obstruction : "#9febe8";
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 1.5;
    polygon((frame.motion?.path_m || scene.route).map(([x, y]) => [x, y, .065]), null, routeColor);
    ctx.setLineDash([]);
    ctx.lineWidth = 1;

    const visible = room ? new Set(frame.visible_ids) : null;
    const nodes = scene.static.slice(2).concat(scene.moving.filter(item =>
      !room || (visible.has(item.id) && (plan || !scene.cutaway_hide.includes(item.id)))
    ).map(item => {
      const sample = preview[item.id];
      return {
        ...item, xyz: sample ? sample.slice(0, 3) : frame.positions_m[item.id],
        yaw_deg: sample ? sample[3] : frame.yaw_deg?.[item.id] || 0,
      };
    }));
    if (frame.obstruction) nodes.push(scene.obstruction);
    const depth = ({xyz: [x, y, z]}) => plan ? z : .38 * x - .80 * y + .35 * z;
    nodes.sort((a, b) => depth(a) - depth(b));
    for (const node of nodes) box(node);
    if (check?.kind === "clearance") {
      ctx.setLineDash([4, 3]);
      ctx.lineWidth = 1.8;
      polygon([...check.outline_m, check.outline_m[0]], null, routeColor);
      ctx.setLineDash([]);
      polygon([...check.blocker_outline_m, check.blocker_outline_m[0]], null, "#f6c959");
      ctx.lineWidth = 1;
    } else if (check?.kind === "alignment") {
      polygon(check.target_line_m, null, "#f6c959");
      ctx.setLineDash([5, 3]);
      polygon(check.approach_line_m, null, routeColor);
      ctx.setLineDash([]);
    }

    function label(title, point, dx, dy, color = "#e0ebf2") {
      const [x, y] = screen(point);
      ctx.fillStyle = color;
      ctx.fillRect(x - 1.5, y - 1.5, 3, 3);
      ctx.strokeStyle = color + "88";
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.lineTo(x + dx, y + dy);
      ctx.stroke();
      ctx.font = (width < 460 ? "9px" : "11px") + " ui-monospace, monospace";
      ctx.textAlign = dx < 0 ? "right" : "left";
      ctx.strokeStyle = "#15202b";
      ctx.lineWidth = 3.5;
      ctx.lineJoin = "round";
      const tx = x + dx + (dx < 0 ? -4 : 4);
      ctx.strokeText(title, tx, y + dy + 3);
      ctx.fillText(title, tx, y + dy + 3);
      ctx.lineWidth = 1;
    }

    if (room) {
      for (const mark of scene.labels) label(mark.text, mark.xyz, -5, 14);
    } else if (!bayDetail) {
      label("RETURNS", [1.10, 1.30, .04], -6, 14);
      label("HANDOFF", [...scene.route[0].slice(0, 2), .04], -3, 21);
      label("SERVICE AISLE", [8.40, scene.route[0][1], .04], -5, 23, routeColor);
      label("UTILITY RUNS", [8.80, 6.46, 1.40], -8, -15);
    }
    if (!room) label("RACK OPENING", scene.rack_center, -13, -25);
    ctx.textAlign = "left";
    ctx.font = "10px ui-monospace, monospace";
    ctx.fillStyle = "#b4c6d1";
    ctx.fillText((bayDetail ? "BAY DETAIL" : view.toUpperCase()) + " / Z UP", 12, 17);
  }

  function pause() {
    if (timer !== null) window.clearInterval(timer);
    timer = null;
    play.textContent = "Play";
    if (typeof play.setAttribute === "function") play.setAttribute("aria-pressed", "false");
    if (currentRegion && typeof currentRegion.setAttribute === "function") {
      currentRegion.setAttribute("aria-live", "polite");
    }
  }

  const mm = metres => (metres * 1000).toLocaleString("en", { maximumFractionDigits: 2 }) + " mm";

  function renderCheck(check) {
    const limitRow = ui("limit-row");
    limitRow.hidden = !check;
    ui("check-row").hidden = !check;
    if (!check) return;
    const result = ui("clearance");
    const title = ui("limit-title");
    const limit = ui("limit");
    if (check.kind === "clearance") {
      const uncertified = check.status === "uncertified";
      const value = uncertified ? check.lower_m : check.status === "held" ? check.witness_m : check.lower_m;
      const note = uncertified ? "Uncertified" : check.status === "held" ? "Test pose" : "Lower bound";
      result.textContent = note + " " + mm(value) + " / " + mm(check.required_m) + " required";
      title.textContent = "Limiting pair";
      limit.textContent = check.component + " / " + check.blocker;
    } else if (check.kind === "alignment") {
      result.textContent = mm(check.lateral_m) + " lateral / " + mm(check.lateral_limit_m) + " limit";
      title.textContent = "Heading and stroke";
      limit.textContent = check.yaw_deg + " deg / " + check.yaw_limit_deg + " deg | " +
        mm(check.stroke_m) + " / " + mm(check.stroke_limit_m);
    } else if (check.kind === "observation") {
      result.textContent = check.label;
      title.textContent = "Result";
      limit.textContent = check.detail;
    } else {
      result.textContent = check.seat_confirmed ? "Seat confirmed" : "Seat unconfirmed";
      title.textContent = "Connection";
      limit.textContent = check.connection_confirmed ? "Confirmed" : "Unconfirmed";
    }
  }

  function showPose() {
    poseSlider.value = poseIndex;
    const total = Number(poseSlider.max) + 1;
    ui("pose-index").textContent = (poseIndex + 1) + " / " + total;
    poseSlider.setAttribute("aria-valuetext", "Pose " + (poseIndex + 1) + " of " + total);
    draw();
  }

  function renderCoordination(frame) {
    const state = frame.coordination;
    const holders = trace.scene.coordination_zone.holders;
    const heading = ui("zone");
    heading.dataset.status = state.status;
    const occupant = state.occupant ? holders[state.occupant] : null;
    if (state.lease) {
      heading.textContent = occupant + " | epoch " + state.lease.epoch;
    } else {
      heading.textContent = zoneLabel[state.status] + (occupant ? " | " + occupant : "");
    }
    const [original, spare] = trace.serials || ["HVAC-001", "HVAC-002"];
    ui("original").textContent = holders[state.custody[original]];
    ui("spare").textContent = holders[state.custody[spare]];
    const receipt = state.transfers.at(-1);
    ui("receipt-row").hidden = !receipt;
    if (receipt) {
      const outcome = {accepted: "Accepted", missing: "Missing", rejected: "Rejected"}[receipt.outcome];
      const old = receipt.outcome === "rejected" ? " / received " + receipt.receipt_attempt : "";
      ui("receipt").textContent = state.transfers.length > 1
        ? state.transfers.length + " receipts recorded"
        : outcome + " | attempt " + receipt.attempt + old;
    }
    decision.value = state.decision ? String(step) : "";
  }

  function setDecisionOptions() {
    const stops = trace.frames.filter(frame => frame.coordination.decision);
    decision.replaceChildren(new Option(room ? "Choose an assembly or service event" : "Choose a coordination event", ""));
    for (const frame of stops) decision.add(new Option(frame.label, frame.step));
    ui("decisions").hidden = stops.length === 0;
  }

  function render() {
    const frame = trace.frames[step];
    host.dataset.held = String(frame.held);
    ui("stage").textContent = frame.stage + (frame.held ? " | Held" : "");
    ui("event").textContent = frame.label;
    ui("detail").textContent = frame.detail;
    ui("actor").textContent = frame.actor;
    if (room) {
      for (const [system, status] of Object.entries(frame.systems)) ui(system).textContent = status;
      ui("requires-row").hidden = !frame.requires.length;
      ui("requires").textContent = frame.requires.map(name => name.replaceAll("-", " ")).join(", ");
    } else {
      ui("utility").textContent = frame.utility;
      ui("installed").textContent = frame.installed;
    }
    renderCoordination(frame);
    renderCheck(frame.check);
    timeline.max = trace.frames.length - 1;
    timeline.value = step;
    timeline.setAttribute("aria-valuetext", "Step " + (step + 1) + " of " + trace.frames.length + ", " + frame.label);
    ui("counter").textContent = (step + 1) + " / " + trace.frames.length;
    prev.disabled = step === 0;
    next.disabled = step === trace.frames.length - 1;
    canvas.setAttribute("aria-label", studyName + " " + view + ". " + frame.label);
    const poses = frame.motion?.poses.length || 0;
    ui("motion").hidden = !poses;
    poseSlider.max = Math.max(0, poses - 1);
    poseIndex = Number(poseSlider.max);
    showPose();
  }

  function seek(index) {
    pause();
    step = index;
    render();
  }

  scenario.addEventListener("change", () => {
    trace = scenarios[scenario.value];
    setDecisionOptions();
    seek(0);
  });
  decision.addEventListener("change", () => {
    if (decision.value !== "") seek(Number(decision.value));
  });
  timeline.addEventListener("input", () => seek(Number(timeline.value)));
  poseSlider.addEventListener("input", () => {
    pause();
    poseIndex = Number(poseSlider.value);
    showPose();
  });
  prev.addEventListener("click", () => seek(step - 1));
  next.addEventListener("click", () => seek(step + 1));
  play.addEventListener("click", () => {
    if (timer !== null) {
      pause();
      return;
    }
    if (prefersReducedMotion()) {
      pause();
      step = step >= trace.frames.length - 1 ? 0 : step + 1;
      render();
      return;
    }
    if (step === trace.frames.length - 1) seek(0);
    play.textContent = "Pause";
    if (typeof play.setAttribute === "function") play.setAttribute("aria-pressed", "true");
    if (currentRegion && typeof currentRegion.setAttribute === "function") {
      currentRegion.setAttribute("aria-live", "off");
    }
    timer = window.setInterval(() => {
      step++;
      render();
      if (step === trace.frames.length - 1) pause();
    }, 1400);
  });
  for (const button of buttons) {
    button.addEventListener("click", () => {
      view = button.dataset.view;
      for (const option of buttons) option.setAttribute("aria-pressed", String(option === button));
      canvas.setAttribute("aria-label", studyName + " " + view + ". " + trace.frames[step].label);
      draw();
    });
  }
  function scheduleDraw() {
    if (typeof window.requestAnimationFrame === "function") {
      if (resizeRaf) return;
      resizeRaf = window.requestAnimationFrame(() => {
        resizeRaf = 0;
        draw();
      });
    } else {
      draw();
    }
  }
  if (typeof document.addEventListener === "function") {
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) pause();
    });
  }
  if (typeof window.addEventListener === "function") {
    window.addEventListener("pagehide", pause);
  }
  for (const control of host.querySelectorAll("[data-replay-control]")) control.hidden = false;
  if ("ResizeObserver" in window) new ResizeObserver(scheduleDraw).observe(canvas);
  else if (typeof window.addEventListener === "function") window.addEventListener("resize", scheduleDraw);
  setDecisionOptions();
  render();
}

const replayBundle = JSON.parse(document.getElementById("acms-bundle").textContent);
mountReplay("room-assembly", replayBundle.room, true);
mountReplay("workcell", replayBundle.workcell, false);
(() => {
  const out = document.getElementById("source-paths");
  if (!out || (out.children && out.children.length > 0)) return;
  for (const key of Object.keys(replayBundle.links).sort()) {
    const item = document.createElement("li");
    const cell = document.createElement("code");
    cell.className = "mono";
    cell.textContent = replayBundle.links[key];
    item.append(cell);
    out.append(item);
  }
})();
"""

SCRIPT_BODY = "\n" + WORKCELL_SCRIPT.strip() + "\n"
SCRIPT_CSP_HASH = base64.b64encode(hashlib.sha256(SCRIPT_BODY.encode("ascii")).digest()).decode("ascii")
CSP_POLICY = (
    "default-src 'none'; "
    "img-src 'self' data:; "
    "style-src 'unsafe-inline'; "
    f"script-src 'sha256-{SCRIPT_CSP_HASH}'; "
    "base-uri 'none'; "
    "form-action 'none'"
)


def _esc(value: object) -> str:
    return escape_ascii_html(value)


def _status_class(status: str) -> str:
    return status.lower().replace(" ", "-").replace("_", "-")


def _href(root_relative: str, root: Path, base: Path) -> str:
    return docs_href(root_relative, root, base)


def _money(value: str) -> str:
    return f"{int(value):,}"


def _gate_rows(corpus: Corpus) -> str:
    rows = []
    for gate in corpus.gates:
        signers = ", ".join(gate.required_signers)
        rows.append(
            "<tr>"
            f'<td class="id">{_esc(gate.gate)}</td>'
            f"<td>{_esc(gate.decision)}</td>"
            f'<td><span class="pill {_status_class(gate.status)}">{_esc(gate.status)}</span></td>'
            f"<td>{_esc(signers)}</td>"
            f'<td>{"-" if not gate.signed_by else _esc(", ".join(gate.signed_by))}</td>'
            f'<td class="mono">{gate.signed_date or "-"}</td>'
            "</tr>"
        )
    return "\n".join(rows)


def _cost_rows(corpus: Corpus) -> str:
    index = corpus.ledger_index
    rows = []
    for column, label in (("owner", "Owner"), ("utility", "Utility")):
        for horizon, years in (("30y", "30 year"), ("60y", "60 year")):
            suffix = f"amount_{horizon}"
            rows.append(
                "<tr>"
                f'<th scope="row">{label}</th>'
                f"<td>{years}</td>"
                f'<td class="num">{_money(getattr(index[(column, "total")], suffix))}</td>'
                f'<td class="num">{_esc(getattr(index[(column, "percent_of_conventional")], suffix))}%</td>'
                f'<td class="num">{_esc(getattr(index[(column, "multiple_over_floor")], suffix))}x</td>'
                f'<td class="num bad">{_esc(getattr(index[(column, "m1_miss_points")], suffix))}</td>'
                "</tr>"
            )
    return "\n".join(rows)


def _matrix_rows(corpus: Corpus) -> str:
    rows = []
    for row in corpus.matrix:
        rows.append(
            "<tr>"
            f"<td>{_esc(row.requirement)}</td>"
            f'<td class="mono">{_esc(row.section)}</td>'
            f'<td><span class="pill {_status_class(row.status)}">{_esc(row.status)}</span></td>'
            f"<td>{_esc(row.evidence)}</td>"
            f"<td>{_esc(row.closing)}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _interface_rows(corpus: Corpus) -> str:
    rows = []
    for row in corpus.interfaces:
        rows.append(
            "<tr>"
            f'<td class="id">{_esc(row.interface_id)}</td>'
            f"<td>{_esc(row.from_actor)}</td>"
            f"<td>{_esc(row.to_actor)}</td>"
            f'<td class="mono">{_esc(row.medium)}</td>'
            f"<td>{_esc(row.direction)}</td>"
            f'<td class="mono">{_esc(row.key_parameter)}</td>'
            f'<td class="mono">{_esc("/".join(row.verification_gate))}</td>'
            f"<td>{_esc(row.owner)}</td>"
            f"<td>{_esc(row.status)}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _docs_link_list(root: Path, base: Path) -> str:
    docs_links = (
        ("docs/index.html", "OCE Explorer Showroom (Studio 1)"),
        ("docs/acms-supply-equipment.html", "ACMS-01 Supply, Materials & Equipment Studio (Studio 4)"),
        ("docs/acms-engineering.html", "ACMS-01 Engineering Verification Studio (Studio 3)"),
        ("docs/acms-room-assembly.md", "Room assembly engineering notes"),
        ("docs/acms-service-bay.md", "Service-bay engineering notes"),
        ("docs/acms-oce-engineering.md", "ACMS-01 <-> OCE-CTL-01 engineering analysis"),
        ("docs/room-assembly-preview.jpg", "Room assembly Blender cutaway preview"),
        ("docs/service-bay-preview.jpg", "Service-bay Blender cutaway preview"),
        ("docs/validation-and-release.md", "Validation and release gate crosswalk"),
        ("docs/engineering-status.md", "OCE engineering status"),
        ("docs/repository-validation.md", "Repository validation guide"),
        ("docs/references.md", "References and corpus sources"),
    )
    items = []
    for target, label in docs_links:
        items.append(f'<li><a href="{_esc(_href(target, root, base))}">{_esc(label)}</a></li>')
    return "\n".join(items)


def _replay_section(corpus: Corpus, base: Path, *, room_study: bool) -> str:
    if room_study:
        prefix = "room-assembly"
        title = "Laundry and utility room"
        eyebrow = "Room construction and maintenance"
        options = room.SCENARIOS
        notes = "docs/acms-room-assembly.md"
        cad = "projects/acms01/cad/room-assembly.scad"
        preview = _esc(_href("docs/room-assembly-preview.jpg", corpus.root, base))
        caption_text = "The cutaway hides the overhead cassette. Dashed outlines show the limiting test pose."
        first_event = "Observe the prepared slab"
        first_detail = "The survey proxy establishes the synthetic room datum."
        first_actor = "Survey proxy"
        original, spare = room.ORIGINAL, room.SPARE
        status_rows = "\n".join(
            f'<div><dt>{label}</dt><dd id="{prefix}-{system}">Offline</dd></div>'
            for system, label in room.SYSTEM_NAMES.items()
        ) + f'<div id="{prefix}-requires-row" hidden><dt>Needs</dt><dd id="{prefix}-requires"></dd></div>'
        legend_items = (
            ("#eeae63", "OCE carrier"), ("#a9a7f0", "Handling head"), ("#56d8cc", "Crawler"),
            ("#c4efad", "Water cartridge"), ("#f6c959", "Electrical"), ("#4da7eb", "Water"),
            ("#8293ed", "Drainage"), ("#87b496", "Ventilation"),
        )
        detail_button = ""
    else:
        prefix = "workcell"
        title = "Service bay"
        eyebrow = "Simulated building lifecycle"
        options = SCENARIOS
        notes = "docs/acms-service-bay.md"
        cad = "projects/acms01/cad/service-bay-section.scad"
        preview = _esc(_href("docs/service-bay-preview.jpg", corpus.root, base))
        caption_text = "The dashed outline marks the limiting test pose. Plan view shades the shared zone coral during quarantine."
        first_event = "Stage the building kit"
        first_detail = "The original cartridge is loaded at the depot. A spare is staged at the handoff pad."
        first_actor = "OCE-CTL-01 carrier proxy"
        original, spare = "HVAC-001", "HVAC-002"
        status_rows = """
        <div><dt>Service</dt><dd id="workcell-utility">Offline</dd></div>
        <div><dt>In rack</dt><dd id="workcell-installed">Empty</dd></div>"""
        legend_items = (
            ("#eeae63", "OCE carrier"), ("#a9a7f0", "Installer"), ("#56d8cc", "Crawler"),
            ("#c4efad", "Cartridge"), ("#abdcee", "Fork head"), ("#f6c959", "Electrical"),
            ("#4da7eb", "Water"), ("#87b496", "Air"),
        )
        detail_button = '<button type="button" data-view="bay" aria-pressed="false">Bay detail</button>'
    notes_href = _esc(_href(notes, corpus.root, base))
    caption = (
        f'{caption_text} CAD source: <code>{_esc(cad)}</code> | '
        f'<a href="{preview}">Blender cutaway</a> | '
        f'<a href="{notes_href}">Study notes</a>'
    )
    scenario_options = "\n".join(
        f'        <option value="{_esc(key)}">{_esc(label)}</option>' for key, label in options.items()
    )
    legend = "\n".join(f'<li style="--swatch:{tint}">{label}</li>' for tint, label in legend_items)
    return f"""<section class="workcell" id="{prefix}" aria-labelledby="{prefix}-title">
  <header class="workcell-head">
    <div>
      <p class="eyebrow">{eyebrow}</p>
      <h2 id="{prefix}-title">{title}</h2>
    </div>
    <div class="workcell-inputs" data-replay-control hidden>
      <label for="{prefix}-scenario">Scenario</label>
      <select id="{prefix}-scenario" aria-label="Scenario">
{scenario_options}
      </select>
      <div class="workcell-views" role="group" aria-label="View">
        <button type="button" data-view="cutaway" aria-pressed="true">Cutaway</button>
        <button type="button" data-view="plan" aria-pressed="false">Plan</button>
{detail_button}
      </div>
    </div>
  </header>
  <div class="workcell-layout">
    <figure class="workcell-figure">
      <canvas id="{prefix}-canvas" role="img" aria-describedby="{prefix}-description" aria-label="{title} cutaway">
        The state of the current step appears next to this drawing.
      </canvas>
      <figcaption id="{prefix}-description">{caption}</figcaption>
      <div class="workcell-motion" id="{prefix}-motion" hidden>
        <label for="{prefix}-pose">Motion preview</label>
        <input type="range" id="{prefix}-pose" min="0" max="0" value="0" step="1">
        <output id="{prefix}-pose-index" for="{prefix}-pose"></output>
      </div>
    </figure>
    <div class="workcell-state">
      <div class="workcell-current" role="status" aria-live="polite">
        <p id="{prefix}-stage">Construction</p>
        <h3 id="{prefix}-event">{first_event}</h3>
        <p id="{prefix}-detail">{first_detail}</p>
      </div>
      <dl>
        <div><dt>Actor</dt><dd id="{prefix}-actor">{first_actor}</dd></div>
        <div><dt>Shared zone</dt><dd id="{prefix}-zone">Available</dd></div>
        <div><dt>{original}</dt><dd id="{prefix}-original">Carrier</dd></div>
        <div><dt>{spare}</dt><dd id="{prefix}-spare">Spare fixture</dd></div>
        <div id="{prefix}-receipt-row" hidden><dt>Receipt</dt><dd id="{prefix}-receipt"></dd></div>
{status_rows}
        <div id="{prefix}-check-row" hidden><dt>Motion check</dt><dd id="{prefix}-clearance"></dd></div>
        <div id="{prefix}-limit-row" hidden><dt id="{prefix}-limit-title">Limit</dt><dd id="{prefix}-limit"></dd></div>
      </dl>
    </div>
  </div>
  <div class="workcell-decisions" id="{prefix}-decisions" hidden>
    <label for="{prefix}-decision">Jump to event</label>
    <select id="{prefix}-decision"></select>
  </div>
  <div class="workcell-controls" data-replay-control hidden>
    <button type="button" id="{prefix}-play" aria-pressed="false">Play</button>
    <button type="button" id="{prefix}-prev" aria-label="Previous step">&larr;</button>
    <button type="button" id="{prefix}-next" aria-label="Next step">&rarr;</button>
    <label for="{prefix}-timeline" class="sr-only">Replay step</label>
    <input type="range" id="{prefix}-timeline" min="0" max="0" value="0" step="1">
    <output id="{prefix}-counter" for="{prefix}-timeline"></output>
  </div>
  <noscript><p>The interactive drawing uses JavaScript. Read the sequence and see the model export commands in <a href="{notes_href}">the engineering notes</a>.</p></noscript>
  <ul class="workcell-legend" aria-label="Drawing legend">
{legend}
  </ul>
</section>"""


def workcell_studio_path(root: Path, out: str | Path | None = None) -> Path:
    """Resolve the output path; relative paths land under the OCE repository root."""
    if out is None:
        return root / WORKCELL_HTML_REL
    path = Path(out)
    return path if path.is_absolute() else root / path


def build_workcell_bundle(corpus: Corpus) -> dict[str, object]:
    """Build the complete workcell replay + corpus JSON bundle once for rendering or CLI output."""
    bundle = corpus.bundle()
    bundle["room"] = {scenario: room.replay(scenario) for scenario in room.SCENARIOS}
    bundle["workcell"] = {scenario: replay(scenario) for scenario in SCENARIOS}
    return bundle


def _source_path_items(links: dict[str, str]) -> str:
    return "\n".join(
        f'<li><code class="mono">{_esc(links[key])}</code></li>'
        for key in sorted(links.keys())
    )


def render_workcell_studio(
    corpus: Corpus,
    out: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> str:
    """Render the complete ACMS-01 Workcell & Corpus Studio as deterministic pure-ASCII HTML.

    ``out`` selects the real output path so relative ``docs/`` links resolve from its
    parent; it defaults to ``docs/acms-workcell.html`` under the OCE repository root.
    """
    output = workcell_studio_path(corpus.root, out)
    base = output.parent.resolve()
    payload = bundle if bundle is not None else build_workcell_bundle(corpus)
    bundle_json = safe_inline_json(payload)
    links_map = payload.get("links")
    source_paths_html = _source_path_items(links_map) if isinstance(links_map, dict) else ""
    matrix = corpus.matrix_counts
    gate_count = len(corpus.gates)
    unsigned = corpus.gate_counts.get("unsigned", 0)
    signed = corpus.gate_counts.get("signed", 0)
    index = corpus.ledger_index
    owner_miss_30 = index[("owner", "m1_miss_points")].amount_30y
    owner_miss_60 = index[("owner", "m1_miss_points")].amount_60y
    utility_miss_30 = index[("utility", "m1_miss_points")].amount_30y
    utility_miss_60 = index[("utility", "m1_miss_points")].amount_60y
    matrix_total = len(corpus.matrix)
    hard_multiple = index[("owner", "hard_multiple_over_floor_memo")].amount_30y
    floor = index[("owner", "floor")].amount_30y
    field_count = len(INTERFACE_HEADER)
    met_count = matrix.get("MET", 0)
    met_noun = "row" if met_count == 1 else "rows"
    if signed:
        gate_phrase = f"{signed} of {gate_count} ACMS gates signed, {unsigned} unsigned."
    else:
        gate_phrase = f"All {gate_count} ACMS gates unsigned."
    description = (
        "Concept-only, AI-assisted research index for automated end-to-end construction "
        f"and maintenance. Compliance verdict: {corpus.verdict}. {gate_phrase}"
    )
    misses = tuple(Decimal(miss) for miss in (owner_miss_30, owner_miss_60, utility_miss_30, utility_miss_60))
    if all(miss <= 0 for miss in misses):
        m1_clause = "every horizon meets it"
    elif all(miss > 0 for miss in misses):
        m1_clause = "no horizon meets it"
    else:
        m1_clause = "the miss is not uniform across horizons"

    rendered = f"""<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
<title>ACMS-01 Workcell &amp; Corpus Studio - Open Construction Equipment</title>
<meta name="description" content="{_esc(description)}">
<style>{STYLE}
{WORKCELL_STYLE}</style>
<noscript><style>.workcell-figure canvas{{display:none!important;}}</style></noscript>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="mast">
  <p class="eyebrow">Open Construction Equipment | AI-assisted concept research studio</p>
  <h1>Buildings that machines build and maintain</h1>
  <p class="dek">Follow a machine crew from staged kits to a finished utility room. Then see whether a crawler can replace a water cartridge without disturbing the finishes or the other services. Concept-only, AI-authored research simulation; no physical validation or build authorization exists.</p>
  <nav class="mast-nav" aria-label="Page sections and companion studios">
    <a href="{_esc(_href("docs/index.html", corpus.root, base))}">OCE Explorer Showroom</a>
    <a href="{_esc(_href("docs/acms-supply-equipment.html", corpus.root, base))}">ACMS-01 Supply &amp; Equipment Studio</a>
    <a href="{_esc(_href("docs/acms-engineering.html", corpus.root, base))}">ACMS-01 Engineering Studio</a>
    <a href="#room-assembly">Room assembly replay</a>
    <a href="#workcell">Service-bay replay</a>
    <a href="{_esc(_href("docs/acms-room-assembly.md", corpus.root, base))}">Engineering notes and exports</a>
    <a href="#s-status">ACMS-01 Concept Corpus</a>
  </nav>
</header>

<main id="main">
{_replay_section(corpus, base, room_study=True)}
{_replay_section(corpus, base, room_study=False)}

<div class="warning" role="note">
  <strong>Concept only | AI-assisted research simulation.</strong> AI-assisted research reference, not a buildable baseline. ACMS-01 is system intent ({signed}/{gate_count} gates signed; verdict remains <strong>{_esc(corpus.verdict)}</strong>); OCE-CTL-01 is one candidate carrier and <code>BUNKER-01</code> one candidate non-habitable enclosure. No construction, occupancy, or physical-autonomy authorization exists. A green repository check is not physical validation.
</div>

<noscript>
  <p class="note">JavaScript is disabled. The interactive canvas replay is hidden; all compliance matrices, gate registers, cost ledgers, interface definitions, and <a href="{_esc(_href("docs/acms-room-assembly.md", corpus.root, base))}">engineering notes</a> remain readable below.</p>
</noscript>

<section aria-labelledby="s-status">
  <h2 id="s-status"><span class="num">01</span>Status</h2>
  <p class="lede">The fixed brief is tested row by row. The compliance verdict stays <strong class="bad">{_esc(corpus.verdict)}</strong>: <strong>{matrix.get("MET", 0)} MET / {matrix.get("PARTLY", 0)} PARTLY / {matrix.get("NOT MET", 0)} NOT MET</strong> of {matrix_total} rows. The {met_count} MET {met_noun} are narrow design rules, not physical results.</p>
  <div class="figures" aria-label="Headline counts">
    <div class="figure"><span class="num bad">{signed}<small> of {gate_count}</small></span><span class="cap">gates passed</span></div>
    <div class="figure"><span class="num bad">{unsigned}<small> of {gate_count}</small></span><span class="cap">gates unsigned</span></div>
    <div class="figure"><span class="num bad">{matrix.get("NOT MET", 0)}<small> of {matrix_total}</small></span><span class="cap">brief rows NOT MET</span></div>
    <div class="figure"><span class="num">{_esc(hard_multiple)}x</span><span class="cap">hard cost over floor</span></div>
  </div>
  <p>The gate register has {gate_count} rows. Only <code>signed</code> counts as a current pass; <code>superseded</code> and <code>withdrawn</code> stay visible but non-current. Counts always sum to {gate_count}. The summary reads <strong>{signed} of {gate_count} passed, {unsigned} unsigned, {corpus.gate_counts.get("superseded", 0)} superseded, {corpus.gate_counts.get("withdrawn", 0)} withdrawn</strong>.</p>
  <p class="note"><strong>M1 misses by {_esc(owner_miss_30)} points at 30 years and {_esc(owner_miss_60)} at 60 on the owner path.</strong> Utility misses are {_esc(utility_miss_30)} and {_esc(utility_miss_60)}. M1 is 50 percent of conventional; {m1_clause}.</p>
</section>

<section aria-labelledby="s-cost">
  <h2 id="s-cost"><span class="num">02</span>Cost floor</h2>
  <p class="lede">All amounts are unmeasured arithmetic pins from the single ledger owner. The materials-plus-energy floor is {_esc(_money(floor))} USD; percent is of the conventional 30/60-year comparison, multiple is over that floor, and the miss column is percentage points above M1. Owner construction is {_esc(corpus.construction_multiple())}x the floor on its own.</p>
  <div class="table-wrap" tabindex="0" role="region" aria-labelledby="cap-cost">
    <table>
      <caption id="cap-cost">Whole-life all-in by finance model; derived cells are recomputed from cost-ledger.csv at load time.</caption>
      <thead><tr><th scope="col">Model</th><th scope="col">Horizon</th><th scope="col" class="num">All-in USD</th><th scope="col" class="num">% conventional</th><th scope="col" class="num">Multiple over floor</th><th scope="col" class="num">M1 miss, points</th></tr></thead>
      <tbody>
{_cost_rows(corpus)}
      </tbody>
    </table>
  </div>
  <p><code>projects/acms01/system/cost-ledger.csv</code> owns the line amounts; <code>projects/acms01/system/cost-ledger-inputs.csv</code> owns every recomputable input; <code>projects/acms01/system/cost-baseline-register.csv</code> owns versions. All baselines are synthetic-unaudited.</p>
</section>

<section aria-labelledby="s-gates">
  <h2 id="s-gates"><span class="num">03</span>Gate status</h2>
  <p class="lede">{signed} passed, {unsigned} unsigned, {corpus.gate_counts.get("superseded", 0)} superseded, {corpus.gate_counts.get("withdrawn", 0)} withdrawn. A signed row needs every required signer, an ISO date, a canonical acceptance path and a matching 64-hex SHA-256.</p>
  <div class="table-wrap" tabindex="0" role="region" aria-labelledby="cap-gates">
    <table>
      <caption id="cap-gates">All {gate_count} ACMS gates in release order.</caption>
      <thead><tr><th scope="col">Gate</th><th scope="col">Decision</th><th scope="col">Status</th><th scope="col">Required signers</th><th scope="col">Signed by</th><th scope="col">Date</th></tr></thead>
      <tbody>
{_gate_rows(corpus)}
      </tbody>
    </table>
  </div>
  <p>Release meaning is owned by the <a href="{_esc(_href("docs/validation-and-release.md", corpus.root, base))}">gate crosswalk</a>; the register is <code>projects/acms01/system/gate-decision-register.csv</code>. ACMS-G3 closes at the P0-S0 exit; ACMS-G5A audits complete after the P0-S8 shakedown.</p>
</section>

<section aria-labelledby="s-matrix">
  <h2 id="s-matrix"><span class="num">04</span>Brief compliance matrix</h2>
  <p class="lede">Every fixed-brief bullet and stage is paraphrased and tested against architecture v1. A row is MET only where a complete mechanism is written; targets keep a row PARTLY. The overall verdict remains DOES NOT SERVE.</p>
  <div class="table-wrap" tabindex="0" role="region" aria-labelledby="cap-matrix">
    <table>
      <caption id="cap-matrix">{matrix_total} rows: {matrix.get("MET", 0)} MET, {matrix.get("PARTLY", 0)} PARTLY, {matrix.get("NOT MET", 0)} NOT MET. Counts sum to {matrix_total}.</caption>
      <thead><tr><th scope="col">Brief requirement</th><th scope="col">v1 section</th><th scope="col">Status</th><th scope="col">Evidence or remaining gap</th><th scope="col">Closing evidence/gate</th></tr></thead>
      <tbody id="matrix-body">
{_matrix_rows(corpus)}
      </tbody>
    </table>
  </div>
</section>

<section aria-labelledby="s-interfaces">
  <h2 id="s-interfaces"><span class="num">05</span>Interface register</h2>
  <p class="lede">All {len(corpus.interfaces)} rows across {field_count} fields. Every row is gated and names an evidence artifact; none is physically installed. Gate lists are ordered.</p>
  <div class="table-wrap" tabindex="0" role="region" aria-labelledby="cap-interfaces">
    <table>
      <caption id="cap-interfaces">Stable interface IDs; the authority and full dictionary are in interface-register.md.</caption>
      <thead><tr><th scope="col">ID</th><th scope="col">From</th><th scope="col">To</th><th scope="col">Medium</th><th scope="col">Direction</th><th scope="col">Key parameter</th><th scope="col">Gate</th><th scope="col">Owner</th><th scope="col">Status</th></tr></thead>
      <tbody id="interface-body">
{_interface_rows(corpus)}
      </tbody>
    </table>
  </div>
  <p>Full CSV: <code>projects/acms01/system/interface-register.csv</code>; field rules: <code>projects/acms01/system/interface-register.md</code>.</p>
</section>

<section aria-labelledby="s-links">
  <h2 id="s-links"><span class="num">06</span>Read next</h2>
  <p class="lede">Docs-scoped studio pages, previews, and engineering notes are linked directly; source-checkout corpus paths are listed below as copyable paths.</p>
  <ul class="links">
{_docs_link_list(corpus.root, base)}
  </ul>
  <h3>Corpus source paths</h3>
  <ol class="paths" id="source-paths">
{source_paths_html}
  </ol>
</section>
</main>

<footer>
  <p>Generated deterministically offline from the parsed corpus by <code>PYTHONPATH=src python3 -m open_construction_equipment acms-workcell</code>. Page text is CC-BY-SA-4.0; CSV data CERN-OHL-S-2.0; Python Apache-2.0. Repository license files live at <code>LICENSE</code>, <code>NOTICE.md</code>, and <code>LICENSES/</code>. Publication does not authorize construction, sign gates, or validate physical performance.</p>
</footer>

<script type="application/json" id="acms-bundle">
{bundle_json}
</script>
<script>{SCRIPT_BODY}</script>
</body>
</html>
"""
    if not rendered.isascii():
        raise ValueError("rendered acms-workcell HTML must be pure ASCII")
    return rendered


def write_workcell_studio(
    corpus: Corpus,
    out: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> Path:
    """Validate target path first, then render and atomically replace."""
    path = workcell_studio_path(corpus.root, out)
    raw_out = None if out is None else str(out)
    path_err = validate_html_out_path(
        path,
        root=corpus.root,
        raw_out=raw_out,
        confine_relative_to_root=out is not None and not Path(out).is_absolute(),
    )
    if path_err is not None:
        raise OSError(path_err)
    data = render_workcell_studio(corpus, path, bundle=bundle).encode("ascii")
    return atomic_write_bytes(path, data, root=corpus.root, prefix=path.name + ".")


def check_workcell_studio(
    corpus: Corpus,
    out: str | Path | None = None,
    *,
    bundle: dict[str, object] | None = None,
) -> tuple[bool, Path, str]:
    """Validate path/existence first, then render and compare bytes without writing."""
    path = workcell_studio_path(corpus.root, out)
    raw_out = None if out is None else str(out)
    path_err = validate_html_out_path(
        path,
        root=corpus.root,
        raw_out=raw_out,
        confine_relative_to_root=out is not None and not Path(out).is_absolute(),
    )
    if path_err is not None:
        return False, path, path_err
    try:
        path.lstat()
    except FileNotFoundError:
        return False, path, "workcell studio HTML output is missing"
    except OSError as exc:
        return False, path, f"workcell studio HTML output is unreadable: {exc}"
    try:
        actual = path.read_bytes()
    except OSError as exc:
        return False, path, f"workcell studio HTML output is unreadable: {exc}"
    rendered = render_workcell_studio(corpus, path, bundle=bundle).encode("ascii")
    if actual != rendered:
        return False, path, html_mismatch_detail(path, actual, rendered)
    return True, path, "workcell studio HTML output is byte-identical"


def check_corpus_with_studio(root: Path | None = None) -> CheckReport:
    """Check the ACMS-01 corpus and also verify the committed workcell studio HTML."""
    resolved = discover_root(root)
    report, corpus = _check_corpus_with_loaded(
        resolved,
        allow_missing_studio_html=(WORKCELL_HTML_REL,),
    )
    if report.has_path_error:
        return report

    errors = list(report.errors)
    has_path_error = False
    studio_path = workcell_studio_path(resolved)
    path_err = validate_html_out_path(studio_path, root=resolved)
    if path_err is not None:
        errors.append(f"site: {path_err}")
        has_path_error = True
    else:
        try:
            studio_path.lstat()
        except FileNotFoundError:
            errors.append(f"site: {WORKCELL_HTML_REL} is missing")
        except OSError as exc:
            errors.append(f"site: cannot stat {WORKCELL_HTML_REL}: {exc}")
            has_path_error = True
        else:
            if not errors and corpus is not None:
                actual = studio_path.read_bytes()
                rendered = render_workcell_studio(corpus, studio_path).encode("ascii")
                if actual != rendered:
                    errors.append(f"site: {WORKCELL_HTML_REL} differs from the rendered corpus")

    if len(errors) == len(report.errors) and not has_path_error:
        return report
    report.errors = errors
    if has_path_error:
        report.has_path_error = True
    return report


site_path = workcell_studio_path
render_site = render_workcell_studio
write_site = write_workcell_studio
check_site = check_workcell_studio

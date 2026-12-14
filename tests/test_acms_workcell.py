# SPDX-License-Identifier: Apache-2.0
"""Acceptance checks for the ACMS-01 service-bay workcell and Studio 2 HTML."""

from __future__ import annotations

import base64
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
import hashlib
from io import StringIO
import json
from math import sqrt
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

from open_construction_equipment.acms_corpus import Corpus, load_corpus
from open_construction_equipment.acms_workcell import (
    SCENARIOS,
    glb_snapshot,
    replay,
    scad_snapshot,
    snapshot_boxes,
)
from open_construction_equipment.acms_workcell_coordination import (
    ORIGINAL_SERIAL,
    SPARE_SERIAL,
    Coordination,
    Observation,
)
from open_construction_equipment.acms_workcell_geometry import Geometry, separation
from open_construction_equipment.acms_workcell_studio import (
    CSP_POLICY,
    SCRIPT_BODY,
    SCRIPT_CSP_HASH,
    WORKCELL_HTML_REL,
    check_workcell_studio,
    render_workcell_studio,
    write_workcell_studio,
)
from open_construction_equipment.cli import main


_NODE_MOCK_DOM_HARNESS = r"""
const fs = require("fs");
const scriptPath = process.argv[2];
const bundlePath = process.argv[3];
const bundleText = fs.readFileSync(bundlePath, "utf8");
const source = fs.readFileSync(scriptPath, "utf8");

let drawOps = 0;
let nonFiniteDraws = [];
function recordDraw(op, ...nums) {
  drawOps++;
  for (const n of nums) {
    if (typeof n === "number" && !Number.isFinite(n)) {
      nonFiniteDraws.push(op + ":" + String(n));
    }
  }
}

class Element {
  constructor(tag, id = null) {
    this.tagName = tag.toUpperCase();
    this.id = id;
    this.hidden = false;
    this.disabled = false;
    this.value = "";
    this.max = "0";
    this.min = "0";
    this.textContent = "";
    this.className = "";
    this.dataset = {};
    this.attributes = {};
    this.children = [];
    this.listeners = {};
    this.clientWidth = 640;
    this.clientHeight = 360;
    this.width = 640;
    this.height = 360;
  }
  setAttribute(k, v) { this.attributes[String(k)] = String(v); }
  getAttribute(k) { return this.attributes[String(k)] ?? null; }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatch(type) {
    for (const fn of (this.listeners[type] || [])) fn({ target: this, currentTarget: this });
  }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = [...nodes]; }
  add(opt) { this.children.push(opt); }
  querySelector(sel) {
    if (sel === ".workcell-current") return this._currentRegion || null;
    return null;
  }
  querySelectorAll(sel) {
    if (sel === "[data-replay-control]") return this._controls || [];
    if (sel === "[data-view]") return this._viewButtons || [];
    return [];
  }
  getContext(kind) {
    if (kind !== "2d") return null;
    return {
      setTransform(a, b, c, d, e, f) { recordDraw("setTransform", a, b, c, d, e, f); },
      clearRect(x, y, w, h) { recordDraw("clearRect", x, y, w, h); },
      fillRect(x, y, w, h) { recordDraw("fillRect", x, y, w, h); },
      strokeRect(x, y, w, h) { recordDraw("strokeRect", x, y, w, h); },
      beginPath() {},
      closePath() {},
      moveTo(x, y) { recordDraw("moveTo", x, y); },
      lineTo(x, y) { recordDraw("lineTo", x, y); },
      arc(x, y, r, s, e) { recordDraw("arc", x, y, r, s, e); },
      ellipse(x, y, rx, ry, rot, s, e) { recordDraw("ellipse", x, y, rx, ry, rot, s, e); },
      rect(x, y, w, h) { recordDraw("rect", x, y, w, h); },
      fill() { drawOps++; },
      stroke() { drawOps++; },
      save() {},
      restore() {},
      translate(x, y) { recordDraw("translate", x, y); },
      rotate(r) { recordDraw("rotate", r); },
      scale(x, y) { recordDraw("scale", x, y); },
      setLineDash() {},
      fillText(t, x, y) { recordDraw("fillText", x, y); if (/\b(NaN|undefined|Infinity)\b/.test(String(t))) nonFiniteDraws.push("text:" + t); },
      strokeText(t, x, y) { recordDraw("strokeText", x, y); },
      roundRect(x, y, w, h) { recordDraw("roundRect", x, y, w, h); },
      quadraticCurveTo(a, b, c, d) { recordDraw("quad", a, b, c, d); },
      bezierCurveTo(a, b, c, d, e, f) { recordDraw("bezier", a, b, c, d, e, f); },
      clip() {},
      measureText(t) { return { width: String(t).length * 7 }; },
      fillStyle: "",
      strokeStyle: "",
      lineWidth: 1,
      font: "",
      textAlign: "",
      textBaseline: "",
      globalAlpha: 1,
    };
  }
}

const byId = new Map();
function ensure(id, tag = "div") {
  if (!byId.has(id)) byId.set(id, new Element(tag, id));
  return byId.get(id);
}

const bundleObj = JSON.parse(bundleText);
const bundleEl = ensure("acms-bundle", "script");
bundleEl.textContent = bundleText;
const sourcePathsEl = ensure("source-paths", "ol");
for (const [label, rel] of Object.entries(bundleObj.links || {})) {
  const li = new Element("li");
  li.textContent = label + ": " + rel;
  sourcePathsEl.append(li);
}

function setupStudy(prefix, viewNames, extraIds) {
  const host = ensure(prefix, "section");
  const c1 = new Element("div");
  c1.hidden = true;
  const c2 = new Element("div");
  c2.hidden = true;
  host._controls = [c1, c2];
  const cur = new Element("div");
  cur.setAttribute("aria-live", "polite");
  host._currentRegion = cur;
  host._viewButtons = viewNames.map((v) => {
    const b = new Element("button");
    b.dataset.view = v;
    b.setAttribute("aria-pressed", v === "cutaway" ? "true" : "false");
    return b;
  });
  const suffixTags = [
    ["scenario", "select"],
    ["canvas", "canvas"],
    ["motion", "div"],
    ["pose", "input"],
    ["pose-index", "output"],
    ["stage", "p"],
    ["event", "h3"],
    ["detail", "p"],
    ["actor", "dd"],
    ["zone", "dd"],
    ["original", "dd"],
    ["spare", "dd"],
    ["receipt-row", "div"],
    ["receipt", "dd"],
    ["check-row", "div"],
    ["clearance", "dd"],
    ["limit-row", "div"],
    ["limit-title", "dt"],
    ["limit", "dd"],
    ["decisions", "div"],
    ["decision", "select"],
    ["play", "button"],
    ["prev", "button"],
    ["next", "button"],
    ["timeline", "input"],
    ["counter", "output"],
  ];
  for (const [suf, tag] of suffixTags.concat(extraIds)) {
    ensure(prefix + "-" + suf, tag);
  }
  ensure(prefix + "-play", "button").setAttribute("aria-pressed", "false");
  ensure(prefix + "-scenario", "select").value = "nominal";
  return host;
}

const roomHost = setupStudy("room-assembly", ["cutaway", "plan"], [
  ["water", "dd"], ["electric", "dd"], ["drain", "dd"], ["air", "dd"],
  ["requires-row", "div"], ["requires", "dd"],
]);
const workcellHost = setupStudy("workcell", ["cutaway", "plan", "bay"], [
  ["utility", "dd"], ["installed", "dd"],
]);

global.Option = function Option(text, value) {
  return { text, value: value === undefined ? text : String(value) };
};
const docListeners = {};
global.document = {
  hidden: false,
  getElementById(id) { return byId.get(id) || null; },
  createElement(tag) { return new Element(tag); },
  addEventListener(type, fn) { (docListeners[type] = docListeners[type] || []).push(fn); },
  dispatch(type) { for (const fn of (docListeners[type] || [])) fn({}); },
};
let nextTimerId = 1;
const activeTimers = new Map();
const intervalDurations = [];
const winListeners = {};
let resizeObserverCb = null;
let reducedMotion = false;
global.window = {
  devicePixelRatio: 1,
  matchMedia(query) { return { matches: reducedMotion && String(query || "").includes("reduced-motion") }; },
  addEventListener(type, fn) { (winListeners[type] = winListeners[type] || []).push(fn); },
  dispatch(type) { for (const fn of (winListeners[type] || [])) fn({}); },
  setInterval(cb, ms) {
    const id = nextTimerId++;
    activeTimers.set(id, cb);
    intervalDurations.push(ms);
    return id;
  },
  clearInterval(id) { activeTimers.delete(id); },
  requestAnimationFrame(cb) { cb(); return 1; },
};
global.ResizeObserver = class {
  constructor(cb) { resizeObserverCb = cb; }
  observe() {}
};

const fn = new Function(source);
fn();

// Verify mount effects and pre-rendered source paths preserved
if (roomHost._controls.some((c) => c.hidden) || workcellHost._controls.some((c) => c.hidden)) {
  throw new Error("replay controls remained hidden after mount");
}
const sourceItems = byId.get("source-paths").children;
const expectedLinks = Object.keys(bundleObj.links).length;
if (sourceItems.length !== expectedLinks) {
  throw new Error(`expected ${expectedLinks} source-paths items, got ${sourceItems.length}`);
}

const BAD_TOK = /\b(NaN|undefined|Infinity)\b/;
function checkReadouts(prefix, extraReadouts) {
  const fields = ["stage", "event", "detail", "actor", "zone", "original", "spare", "receipt", "clearance", "limit", "counter", "pose-index"].concat(extraReadouts);
  for (const f of fields) {
    const el = byId.get(prefix + "-" + f);
    if (el && BAD_TOK.test(el.textContent)) {
      throw new Error(`bad token in ${prefix}-${f}: ${el.textContent}`);
    }
  }
}

// Verify all 4 renderCheck branches + quarantined + rejected across every scenario
const observedCheckKinds = new Set();
let sawQuarantined = false;
let sawRejected = false;
const studySpecs = [
  ["room-assembly", roomHost, Object.keys(bundleObj.room), ["water", "electric", "drain", "air", "requires"]],
  ["workcell", workcellHost, Object.keys(bundleObj.workcell), ["utility", "installed"]],
];
for (const [prefix, host, scenarioKeys, extraReadouts] of studySpecs) {
  const scenarioSel = byId.get(prefix + "-scenario");
  const timeline = byId.get(prefix + "-timeline");
  const poseSlider = byId.get(prefix + "-pose");
  let sawMotionPose = 0;
  for (const skey of scenarioKeys) {
    scenarioSel.value = skey;
    scenarioSel.dispatch("change");
    const frames = (prefix === "room-assembly" ? bundleObj.room : bundleObj.workcell)[skey].frames;
    for (let i = 0; i < frames.length; i++) {
      timeline.value = String(i);
      timeline.dispatch("input");
      if (!byId.get(prefix + "-motion").hidden) {
        poseSlider.value = "0";
        poseSlider.dispatch("input");
        sawMotionPose += 1;
      }
      if (frames[i].check && frames[i].check.kind) observedCheckKinds.add(frames[i].check.kind);
      if (frames[i].coordination?.status === "quarantined" && byId.get(prefix + "-zone").textContent.includes("Quarantined")) {
        sawQuarantined = true;
      }
      if ((frames[i].coordination?.transfers || []).some((r) => r.outcome === "rejected") && byId.get(prefix + "-receipt").textContent.includes("Rejected")) {
        sawRejected = true;
      }
      checkReadouts(prefix, extraReadouts);
    }
    for (const btn of host._viewButtons) btn.dispatch("click");
  }
  if (sawMotionPose <= 0) throw new Error(prefix + " did not exercise motion poseSlider branch");
}
for (const kind of ["clearance", "alignment", "observation", "verification"]) {
  if (!observedCheckKinds.has(kind)) throw new Error("missing renderCheck branch: " + kind);
}
if (!sawQuarantined) throw new Error("did not exercise quarantined zone branch");
if (!sawRejected) throw new Error("did not exercise rejected receipt branch");

// Verify interval stepping, aria-pressed, aria-live, final-frame auto-pause, and visibilitychange pause
for (const [prefix, host] of [["room-assembly", roomHost], ["workcell", workcellHost]]) {
  const scenarioSel = byId.get(prefix + "-scenario");
  const playBtn = byId.get(prefix + "-play");
  const nextBtn = byId.get(prefix + "-next");
  const prevBtn = byId.get(prefix + "-prev");
  const decisionSel = byId.get(prefix + "-decision");

  scenarioSel.value = "nominal";
  scenarioSel.dispatch("change");
  nextBtn.dispatch("click");
  prevBtn.dispatch("click");
  if (decisionSel.children.length > 1) {
    decisionSel.value = decisionSel.children[1].value;
    decisionSel.dispatch("change");
  }

  // Start playback and tick until final frame auto-pauses
  playBtn.dispatch("click");
  if (activeTimers.size !== 1) throw new Error(prefix + " play did not register timer");
  if (playBtn.getAttribute("aria-pressed") !== "true") throw new Error(prefix + " aria-pressed not true");
  if (host._currentRegion.getAttribute("aria-live") !== "off") throw new Error(prefix + " aria-live not off during play");
  for (let guard = 0; guard < 100 && activeTimers.size > 0; guard++) {
    for (const cb of Array.from(activeTimers.values())) cb();
  }
  if (activeTimers.size !== 0) throw new Error(prefix + " playback did not auto-pause at final frame");
  if (playBtn.getAttribute("aria-pressed") !== "false") throw new Error(prefix + " aria-pressed not reset on auto-pause");
  if (host._currentRegion.getAttribute("aria-live") !== "polite") throw new Error(prefix + " aria-live not restored on auto-pause");

  // Restart playback and pause via visibilitychange
  playBtn.dispatch("click");
  if (activeTimers.size !== 1) throw new Error(prefix + " restart from final frame failed");
  global.document.hidden = true;
  global.document.dispatch("visibilitychange");
  global.document.hidden = false;
  if (activeTimers.size !== 0) throw new Error(prefix + " visibilitychange did not pause playback");

  // Under prefers-reduced-motion: reduce, Play single-steps without scheduling setInterval and wraps at end
  reducedMotion = true;
  const timelineEl = byId.get(prefix + "-timeline");
  timelineEl.value = "0";
  timelineEl.dispatch("input");
  playBtn.dispatch("click");
  if (activeTimers.size !== 0) throw new Error(prefix + " reduced-motion play must not register setInterval");
  if (timelineEl.value !== 1 && String(timelineEl.value) !== "1") {
    throw new Error(prefix + " reduced-motion play did not advance to step 1: " + timelineEl.value);
  }
  timelineEl.value = String(timelineEl.max);
  timelineEl.dispatch("input");
  playBtn.dispatch("click");
  if (activeTimers.size !== 0) throw new Error(prefix + " reduced-motion wrap must not register setInterval");
  if (timelineEl.value !== 0 && String(timelineEl.value) !== "0") {
    throw new Error(prefix + " reduced-motion play at final frame did not wrap to 0: " + timelineEl.value);
  }
  reducedMotion = false;
}
if (resizeObserverCb) resizeObserverCb();
if (drawOps < 500) throw new Error("expected substantial finite canvas draws, got " + drawOps);
if (nonFiniteDraws.length) throw new Error("non-finite canvas draw args: " + nonFiniteDraws.slice(0, 5).join(", "));
"""


class WorkcellTests(unittest.TestCase):
    def test_nominal_replaces_original_and_verifies_while_isolated(self):
        trace = replay("nominal")
        self.assertEqual(trace["schema"], "material-to-mansion/service-bay/1")
        frames = trace["frames"]
        self.assertEqual(
            [frame["event"] for frame in frames],
            [
                "staged", "delivered", "installed", "commissioned", "faulted", "isolated",
                "accessed", "turned", "aligned", "grasped", "removed", "turned-loaded",
                "returned-to-dock", "returned", "spare-approach", "spare-turned", "replaced",
                "verified", "tool-stowed", "exit-turn", "parked", "restored",
            ],
        )
        by_event = {frame["event"]: frame for frame in frames}
        for frame in frames[5:-1]:
            self.assertEqual(frame["utility"], "Isolated")
        original_rack_position = by_event["installed"]["positions_m"]["original"]
        self.assertTrue(by_event["installed"]["handoff_confirmed"])
        self.assertNotEqual(
            by_event["installed"]["positions_m"]["installer"],
            by_event["delivered"]["positions_m"]["installer"],
        )
        self.assertEqual(by_event["restored"]["positions_m"]["spare"], original_rack_position)
        self.assertEqual(by_event["restored"]["installed"], "Replacement cartridge")
        self.assertEqual(by_event["restored"]["utility"], "Running")
        self.assertEqual(
            by_event["restored"]["positions_m"]["original"],
            by_event["returned"]["positions_m"]["original"],
        )
        self.assertNotEqual(by_event["restored"]["positions_m"]["original"], original_rack_position)

    def test_obstruction_holds_at_dock_and_retains_original(self):
        trace = replay("blocked-aisle")
        before, held = trace["frames"][-2:]
        self.assertLess(held["clearance_m"], trace["required_clearance_m"])
        self.assertEqual((held["event"], held["held"], held["obstruction"]), ("route-held", True, True))
        self.assertEqual((held["installed"], held["utility"]), ("Original cartridge", "Isolated"))
        self.assertEqual(held["positions_m"], before["positions_m"])
        crawler = next(box for box in trace["scene"]["moving"] if box["id"] == "crawler")
        self.assertAlmostEqual(trace["required_clearance_m"], crawler["size"][1] + 0.04)

    def test_turn_clips_between_clear_endpoints_and_preserves_pose(self):
        trace = replay("turn-clips")
        before, held = trace["frames"][-2:]
        boxes = {box.id: box for box in snapshot_boxes(trace, held["step"])}
        crawler = boxes["crawler"]
        crate = boxes["obstruction"]
        check = held["check"]
        for yaw in (0, 90):
            self.assertGreater(separation(replace(crawler, yaw_deg=yaw), crate), check["required_m"])
        self.assertEqual((check["status"], check["blocker_id"]), ("held", "obstruction"))
        self.assertLess(check["witness_m"], 0)
        self.assertTrue(0 < check["t"] < 1)
        self.assertEqual(before["positions_m"], held["positions_m"])
        self.assertEqual(before["yaw_deg"], held["yaw_deg"])
        self.assertEqual(held["motion"]["poses"], [])
        self.assertEqual((held["installed"], held["utility"]), ("Original cartridge", "Isolated"))

    def test_aisle_geometry_changes_straight_approach_at_margin(self):
        for width, passes in ((.7598, False), (.76, True), (.7602, True)):
            with self.subTest(width=width):
                trace = replay("nominal", Geometry(aisle_width_m=width))
                approach = trace["frames"][6]
                self.assertEqual(approach["held"], not passes)
                self.assertAlmostEqual(approach["check"]["witness_m"], (width - .72) / 2)

    def test_cartridge_envelope_controls_withdrawal_before_rack_state_changes(self):
        trace = replay("nominal", Geometry(opening_width_m=.5498))
        before, held = trace["frames"][-2:]
        self.assertEqual(before["event"], "grasped")
        self.assertEqual(
            (held["event"], held["installed"], held["utility"]),
            ("motion-held", "Original cartridge", "Isolated"),
        )
        self.assertEqual(held["check"]["component"], "Original cartridge")
        self.assertAlmostEqual(held["check"]["witness_m"], .0199)
        self.assertEqual(before["positions_m"], held["positions_m"])

    def test_overlapping_cartridge_never_commissions_and_touch_fails_positive_margin(self):
        for opening, outcome in ((.50999999998, "installation-held"), (.510000000001, "motion-held")):
            with self.subTest(opening=opening):
                geometry = Geometry(opening_width_m=opening, clearance_m=1e-12)
                trace = replay("nominal", geometry)
                end = trace["frames"][-1]
                self.assertEqual(end["event"], outcome)
                self.assertNotIn("restored", [frame["event"] for frame in trace["frames"]])
                if outcome == "installation-held":
                    self.assertEqual((end["utility"], end["installed"]), ("Offline", "Empty"))

    def test_alignment_and_connection_fail_with_different_rack_states(self):
        for scenario, event, installed in (
            ("misaligned-cartridge", "alignment-held", "Original cartridge"),
            ("failed-verification", "verification-held", "Replacement cartridge"),
        ):
            with self.subTest(scenario=scenario):
                frames = replay(scenario)["frames"]
                self.assertNotIn("restored", [frame["event"] for frame in frames])
                self.assertEqual(
                    (frames[-1]["event"], frames[-1]["utility"], frames[-1]["installed"]),
                    (event, "Isolated", installed),
                )
                self.assertEqual(frames[-1]["check"]["status"], "held")
        stroke = replay("nominal", Geometry(tool_stroke_m=1.03))["frames"][-1]
        self.assertEqual(stroke["event"], "alignment-held")
        self.assertGreater(stroke["check"]["stroke_m"], stroke["check"]["stroke_limit_m"])
        heading = replay("misaligned-cartridge", Geometry(keyed_lateral_tolerance_m=.04))["frames"][-1]["check"]
        self.assertLessEqual(heading["lateral_m"], heading["lateral_limit_m"])
        self.assertGreater(heading["yaw_deg"], heading["yaw_limit_deg"])

    def test_unconfirmed_handoff_keeps_part_at_carrier_and_service_offline(self):
        staged, delivered, held = replay("unconfirmed-handoff")["frames"]
        self.assertEqual(
            (staged["event"], delivered["event"], held["event"]),
            ("staged", "delivered", "handoff-held"),
        )
        self.assertEqual((held["installed"], held["utility"], held["held"]), ("Empty", "Offline", True))
        self.assertFalse(held["handoff_confirmed"])
        self.assertEqual(held["positions_m"], delivered["positions_m"])

    def test_delayed_receipt_only_commits_on_the_current_attempt(self):
        trace = replay("handoff-retry")
        frames = {frame["event"]: frame for frame in trace["frames"]}
        delivered = frames["delivered"]
        for name in ("installer-waits", "handoff-held", "receipt-stale"):
            with self.subTest(event=name):
                frame = frames[name]
                self.assertTrue(frame["held"])
                self.assertEqual(frame["utility"], "Offline")
                self.assertEqual(frame["positions_m"], delivered["positions_m"])
                self.assertEqual(frame["coordination"]["custody"][ORIGINAL_SERIAL], "carrier")
                self.assertEqual(frame["coordination"]["lease"]["actor"], "carrier")
        stale = frames["receipt-stale"]["coordination"]["transfers"][0]
        accepted = frames["handoff-received"]["coordination"]["transfers"][0]
        self.assertEqual((stale["attempt"], stale["receipt_attempt"], stale["outcome"]), (2, 1, "rejected"))
        self.assertEqual((accepted["attempt"], accepted["receipt_attempt"], accepted["outcome"]), (2, 2, "accepted"))
        self.assertEqual(frames["handoff-received"]["coordination"]["custody"][ORIGINAL_SERIAL], "handoff-pad")
        self.assertEqual(frames["carrier-cleared"]["coordination"]["status"], "available")
        pickup = frames["installer-admitted"]["coordination"]
        self.assertEqual((pickup["lease"]["actor"], pickup["custody"][ORIGINAL_SERIAL]), ("installer", "installer"))
        self.assertEqual(trace["frames"][-1]["event"], "restored")

    def test_lease_loss_requires_stationary_observation_reset_and_rearm(self):
        trace = replay("lease-recovery")
        frames = {frame["event"]: frame for frame in trace["frames"]}
        withdrawn = frames["removed"]
        expired = frames["lease-expired"]["coordination"]
        self.assertEqual(expired["tick"], withdrawn["coordination"]["lease"]["expires_tick"])
        for name, status in (
            ("lease-expired", "quarantined"),
            ("carrier-waits", "quarantined"),
            ("occupancy-confirmed", "reset-required"),
            ("crawler-reset", "rearm-required"),
            ("crawler-rearmed", "reserved"),
        ):
            with self.subTest(event=name):
                frame = frames[name]
                state = frame["coordination"]
                self.assertEqual((state["status"], state["occupant"]), (status, "crawler"))
                self.assertEqual(frame["positions_m"], withdrawn["positions_m"])
                self.assertEqual(frame["yaw_deg"], withdrawn["yaw_deg"])
                self.assertEqual(state["custody"], withdrawn["coordination"]["custody"])
                self.assertEqual((frame["installed"], frame["utility"]), ("Empty", "Isolated"))
                self.assertIsNone(frame["motion"])
                if status != "reserved":
                    self.assertIsNone(state["lease"])
        rearmed = frames["crawler-rearmed"]["coordination"]["lease"]
        self.assertGreater(rearmed["epoch"], withdrawn["coordination"]["lease"]["epoch"])
        self.assertEqual(frames["turned-loaded"]["check"]["status"], "clear")
        self.assertEqual(frames["crawler-faces-apron"]["yaw_deg"]["crawler"], -90)
        self.assertEqual(frames["crawler-on-apron"]["check"]["status"], "clear")
        self.assertEqual(frames["crawler-on-apron"]["yaw_deg"]["crawler"], -90)
        self.assertNotIn("crawler", frames["crawler-aligns-exit"]["yaw_deg"])
        self.assertEqual(frames["crawler-exited"]["check"]["status"], "clear")
        self.assertEqual(frames["zone-cleared"]["coordination"]["status"], "available")
        admitted = frames["carrier-readmitted"]
        self.assertLess(frames["crawler-exited"]["step"], admitted["step"])
        self.assertEqual(admitted["coordination"]["lease"]["actor"], "carrier")
        self.assertNotEqual(admitted["positions_m"]["carrier"], frames["carrier-waits"]["positions_m"]["carrier"])
        self.assertEqual(trace["frames"][-1]["utility"], "Running")

    def test_conflicting_observation_keeps_cartridge_and_zone_quarantined(self):
        trace = replay("lease-unresolved")
        end = trace["frames"][-1]
        self.assertEqual(
            (end["event"], end["held"], end["utility"], end["installed"]),
            ("observation-conflict", True, "Isolated", "Empty"),
        )
        withdrawn = next(frame for frame in trace["frames"] if frame["event"] == "removed")
        self.assertEqual(end["positions_m"], withdrawn["positions_m"])
        state = end["coordination"]
        self.assertEqual((state["status"], state["occupant"]), ("quarantined", "crawler"))
        self.assertEqual(state["observation"]["serials"], ())
        self.assertFalse(state["observation"]["matched"])
        self.assertEqual(state["custody"][ORIGINAL_SERIAL], "crawler")
        self.assertIsNone(state["lease"])

    def test_rack_and_reservation_match_custody_in_every_scenario(self):
        for scenario in SCENARIOS:
            for frame in replay(scenario)["frames"]:
                state = frame["coordination"]
                with self.subTest(scenario=scenario, event=frame["event"]):
                    self.assertEqual(set(state["custody"]), {ORIGINAL_SERIAL, SPARE_SERIAL})
                    rack = [serial for serial, holder in state["custody"].items() if holder == "rack"]
                    expected = {
                        "Empty": [],
                        "Original cartridge": [ORIGINAL_SERIAL],
                        "Replacement cartridge": [SPARE_SERIAL],
                    }
                    self.assertEqual(rack, expected[frame["installed"]])
                    if state["lease"]:
                        self.assertEqual(state["lease"]["actor"], state["occupant"])
                        self.assertGreater(state["lease"]["expires_tick"], state["tick"])

    def test_authority_rejects_mismatched_receipts_and_unsafe_reentry(self):
        model = Coordination()
        self.assertTrue(model.claim("carrier"))
        self.assertFalse(model.claim("installer"))
        offer = model.offer("carrier", ORIGINAL_SERIAL, "carrier", "handoff-pad", "handoff-pad")
        self.assertFalse(model.accept("carrier", replace(offer, serial=SPARE_SERIAL)))
        self.assertFalse(model.accept("carrier", replace(offer, at="returns-pad")))
        self.assertFalse(model.release("carrier", observed_outside=False))
        model.advance(model.lease.expires_tick)
        self.assertFalse(model.accept("carrier", offer))
        self.assertFalse(model.claim("installer"))
        self.assertFalse(model.release("carrier", observed_outside=True))
        report = Observation(model.tick, "carrier", (3.6, 3.2, .45), 0, (ORIGINAL_SERIAL,))
        self.assertFalse(model.reconcile(report, report))
        model.advance()
        self.assertFalse(model.reconcile(report, replace(report, tick=model.tick)))
        report = replace(report, tick=model.tick)
        self.assertTrue(model.reconcile(report, report))
        self.assertFalse(model.rearm("carrier"))
        self.assertTrue(model.reset("carrier"))
        self.assertFalse(model.permits("carrier"))
        self.assertFalse(model.rearm("installer"))
        self.assertTrue(model.rearm("carrier"))
        self.assertFalse(model.accept("carrier", offer))
        current = model.offer("carrier", ORIGINAL_SERIAL, "carrier", "handoff-pad", "handoff-pad")
        self.assertTrue(model.accept("carrier", current))
        self.assertFalse(model.accept("carrier", current))
        self.assertEqual(model.custody[ORIGINAL_SERIAL], "handoff-pad")

    def test_browser_embeds_identical_replays(self):
        html = (ROOT / WORKCELL_HTML_REL).read_text(encoding="utf-8")
        script = re.search(r'<script type="application/json" id="acms-bundle">\n(.*?)\n</script>', html, re.S)
        self.assertIsNotNone(script)
        embedded = json.loads(script.group(1))["workcell"]
        expected = json.loads(json.dumps({key: replay(key) for key in SCENARIOS}))
        self.assertEqual(embedded, expected)

    def test_glb_matches_trace_positions_and_dimensions(self):
        trace = replay("blocked-aisle")
        step = trace["frames"][-1]["step"]
        binary = glb_snapshot(trace, step)
        self.assertEqual(binary, glb_snapshot(replay("blocked-aisle"), step))
        self.assertEqual(struct.unpack_from("<4sII", binary), (b"glTF", 2, len(binary)))
        size, kind = struct.unpack_from("<I4s", binary, 12)
        self.assertEqual(kind, b"JSON")
        scene = json.loads(binary[20:20 + size])
        mesh_size, kind = struct.unpack_from("<I4s", binary, 20 + size)
        self.assertEqual((mesh_size, kind), (scene["buffers"][0]["byteLength"], b"BIN\0"))
        nodes = {node["name"]: node for node in scene["nodes"]}
        self.assertIn("obstruction", nodes)
        x, y, z = trace["frames"][step]["positions_m"]["crawler"]
        self.assertEqual(nodes["crawler"]["translation"], [x, z, -y])
        box = next(box for box in trace["scene"]["moving"] if box["id"] == "crawler")
        sx, sy, sz = box["size"]
        self.assertEqual(nodes["crawler"]["scale"], [sx, sz, sy])

    def test_rotated_motion_samples_match_snapshot_and_export(self):
        trace = replay("nominal")
        frame = next(frame for frame in trace["frames"] if frame["event"] == "turned")
        samples = frame["motion"]["poses"]
        self.assertEqual([samples[i]["crawler"][3] for i in (0, 4, 8)], [0, 45, 90])
        self.assertEqual(samples[-1]["crawler"], [*frame["positions_m"]["crawler"], frame["yaw_deg"]["crawler"]])
        self.assertNotEqual(samples[0]["crawler-track-left"][:3], samples[-1]["crawler-track-left"][:3])
        data = glb_snapshot(trace, frame["step"])
        size = struct.unpack_from("<I", data, 12)[0]
        node = next(node for node in json.loads(data[20:20 + size])["nodes"] if node["name"] == "crawler")
        for actual, expected in zip(node["rotation"], [0, sqrt(.5), 0, sqrt(.5)], strict=True):
            self.assertAlmostEqual(actual, expected)
        self.assertIn('"#56d8cc", 90); // crawler', scad_snapshot(trace, frame["step"]))
        withdrawal = next(frame for frame in trace["frames"] if frame["event"] == "removed")
        self.assertEqual(
            (ROOT / "docs/service-bay-cutaway.glb").read_bytes(),
            glb_snapshot(trace, withdrawal["step"]),
        )

    def test_cli_rejects_out_of_range_step_without_writing(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stderr(StringIO()) as stderr:
            target = Path(directory) / "scene.glb"
            self.assertEqual(
                main(["acms-workcell", "--study", "service-bay", "--glb", str(target), "--step", "99"]),
                2,
            )
            self.assertFalse(target.exists())
            self.assertIn("valid zero-based replay step", stderr.getvalue())

    def test_cad_envelopes_export_scenario_geometry_in_millimetres(self):
        trace = replay("blocked-aisle")
        nominal = replay("nominal")
        blocked = scad_snapshot(trace, trace["frames"][-1]["step"])
        self.assertIn('envelope([7500, 2850, 300], [900, 700, 600], "#ff826b"); // obstruction', blocked)
        self.assertIn('envelope([4200, 3200, 250], [940, 720, 440], "#56d8cc"); // crawler', blocked)
        self.assertNotIn("// obstruction", scad_snapshot(nominal, 0))
        cut = scad_snapshot(nominal, 9, section=True)
        self.assertIn('view = "Rack section"', cut)
        self.assertIn("opening_width = 630;", cut)
        self.assertIn("cartridge_height = 280;", cut)
        self.assertEqual(
            (ROOT / "projects/acms01/cad/service-bay-section.scad").read_text(encoding="utf-8"),
            cut,
        )

    def test_cli_rejects_invalid_geometry_without_writing(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stderr(StringIO()) as stderr:
            geometry = Path(directory) / "geometry.json"
            geometry.write_text('{"opening_width_m": false}', encoding="utf-8")
            target = Path(directory) / "scene.scad"
            self.assertEqual(
                main([
                    "acms-workcell",
                    "--study",
                    "service-bay",
                    "--geometry",
                    str(geometry),
                    "--scad",
                    str(target),
                ]),
                2,
            )
            self.assertFalse(target.exists())
            self.assertIn("opening_width_m must be positive", stderr.getvalue())

    def test_cli_service_bay_export_flags_and_validation(self):
        output = StringIO()
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(output):
            scad_out = Path(directory) / "bay.scad"
            rc = main([
                "acms-workcell",
                "--study",
                "service-bay",
                "--scenario",
                "blocked-aisle",
                "--scad",
                str(scad_out),
                "--step",
                "0",
            ])
            self.assertEqual(rc, 0)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["schema"], "material-to-mansion/service-bay/1")
            self.assertEqual(scad_out.read_text(encoding="utf-8"), scad_snapshot(payload, 0))
        with redirect_stderr(StringIO()) as stderr:
            self.assertEqual(main(["acms-workcell", "--study", "all", "--scenario", "nominal"]), 2)
            self.assertIn("--study service-bay or --study room-assembly", stderr.getvalue())
            self.assertEqual(main(["acms-workcell", "--study", "room-assembly", "--geometry", "x.json"]), 2)


class WorkcellStudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.corpus: Corpus = load_corpus(ROOT)
        cls.html = render_workcell_studio(cls.corpus)

    def test_page_contract_and_pure_ascii(self) -> None:
        self.assertTrue(
            self.html.startswith("<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->\n<!doctype html>\n<html lang=\"en\">")
        )
        self.assertTrue(self.html.isascii(), "docs/acms-workcell.html must be pure ASCII")
        self.assertNotIn("../", self.html, "docs/acms-workcell.html must not contain ../ parent links")
        self.assertIn('<meta name="viewport"', self.html)
        self.assertIn("Concept only", self.html)
        self.assertIn("DOES NOT SERVE", self.html)
        self.assertIn("2 MET / 18 PARTLY / 8 NOT MET", self.html)
        self.assertIn("0 of 12 passed, 12 unsigned", self.html)
        self.assertNotIn('id="tab-acms"', self.html)
        self.assertIn(":focus-visible", self.html)
        self.assertRegex(self.html, r'<ol class="paths" id="source-paths">\s*<li>')
        self.assertIn("Buildings that machines build and maintain", self.html)

    def test_unsigned_summary_and_gate_rows(self) -> None:
        self.assertIn("gates passed", self.html)
        self.assertIn("gates unsigned", self.html)
        self.assertIn("0 of 12 passed, 12 unsigned, 0 superseded, 0 withdrawn", self.html)
        self.assertIn("Counts always sum to 12", self.html)
        for gate in (
            "ACMS-G0", "ACMS-G0F", "ACMS-G1", "ACMS-G2", "ACMS-G3", "ACMS-G4A",
            "ACMS-G4B", "ACMS-G4C", "ACMS-G5A", "ACMS-G5", "ACMS-G6", "ACMS-G7",
        ):
            self.assertIn(f">{gate}</td>", self.html)

    def test_matrix_interface_and_table_widths(self) -> None:
        body = re.search(r'<tbody id="matrix-body">(.*?)</tbody>', self.html, re.S)
        self.assertIsNotNone(body)
        self.assertEqual(body.group(1).count("<tr>"), 28)
        self.assertIn("28 rows: 2 MET, 18 PARTLY, 8 NOT MET", self.html)

        iface_body = re.search(r'<tbody id="interface-body">(.*?)</tbody>', self.html, re.S)
        self.assertIsNotNone(iface_body)
        self.assertEqual(iface_body.group(1).count("<tr>"), 61)
        self.assertIn("projects/acms01/system/interface-register.csv", self.html)

        tables = re.findall(r"<table>(.*?)</table>", self.html, re.S)
        self.assertEqual(len(tables), 4)
        for table in tables:
            width = len(re.findall(r'<th scope="col"', table))
            self.assertGreater(width, 0)
            for row in re.findall(r"<tr>(.*?)</tr>", table, re.S):
                if '<th scope="col"' in row:
                    continue
                self.assertEqual(len(re.findall(r"<t[dh][ >]", row)), width, row[:120])

    def test_all_local_hrefs_exist_without_external_deps(self) -> None:
        self.assertNotIn("http://", self.html)
        self.assertNotIn("https://", self.html)
        self.assertNotIn("<script src=", self.html)
        self.assertNotIn("<link ", self.html)
        self.assertNotIn("@import", self.html)
        self.assertEqual(self.html.count("<script"), 2)

        links = re.findall(r'href="([^"]+)"', self.html)
        self.assertTrue(links)
        for target in links:
            if target.startswith("#"):
                continue
            self.assertFalse(target.startswith(("http://", "https://", "../")), target)
            resolved = (ROOT / "docs" / target).resolve()
            self.assertTrue(resolved.is_file(), target)

        for required in (
            "index.html",
            "acms-engineering.html",
            "acms-room-assembly.md",
            "acms-service-bay.md",
            "acms-oce-engineering.md",
            "room-assembly-preview.jpg",
            "service-bay-preview.jpg",
            "validation-and-release.md",
            "references.md",
        ):
            self.assertIn(f'href="{required}"', self.html)

    def test_csp_sha256_matches_inline_script(self) -> None:
        meta = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', self.html)
        self.assertIsNotNone(meta)
        self.assertEqual(meta.group(1), CSP_POLICY)

        exec_scripts = re.findall(r"<script>(.*?)</script>", self.html, re.S)
        self.assertEqual(len(exec_scripts), 1)
        script_body = exec_scripts[0]
        self.assertEqual(script_body, SCRIPT_BODY)
        digest = base64.b64encode(hashlib.sha256(script_body.encode("ascii")).digest()).decode("ascii")
        self.assertEqual(digest, SCRIPT_CSP_HASH)
        self.assertIn(f"script-src 'sha256-{digest}'", meta.group(1))
        self.assertNotIn("'unsafe-inline'", meta.group(1).split("script-src", 1)[1])

    def test_bundle_json_roundtrip_and_study_isolation_from_explorer_bundle(self) -> None:
        match = re.search(r'<script type="application/json" id="acms-bundle">\n(.*?)\n</script>', self.html, re.S)
        self.assertIsNotNone(match)
        bundle = json.loads(match.group(1))
        self.assertEqual(bundle["gate_count"], 12)
        self.assertEqual(bundle["gates_passed"], 0)
        self.assertEqual(bundle["register_rows"], 61)
        self.assertEqual(bundle["matrix"], {"met": 2, "partly": 18, "not_met": 8})
        self.assertEqual(bundle["status"], "DOES NOT SERVE")
        self.assertIn("room", bundle)
        self.assertIn("workcell", bundle)
        self.assertEqual(bundle["room"]["nominal"]["schema"], "material-to-mansion/room-assembly/1")
        self.assertEqual(bundle["workcell"]["nominal"]["schema"], "material-to-mansion/service-bay/1")

        # Confirm the ~1.05 MB Study 1-2 replay traces stay out of docs/data/explorer-bundle.json.
        explorer_bundle_path = ROOT / "docs/data/explorer-bundle.json"
        explorer_text = explorer_bundle_path.read_text(encoding="utf-8")
        self.assertNotIn("material-to-mansion/service-bay/1", explorer_text)
        self.assertNotIn("material-to-mansion/room-assembly/1", explorer_text)
        explorer_data = json.loads(explorer_text)
        self.assertNotIn("workcell", explorer_data)
        self.assertNotIn("room", explorer_data)

    def test_escaping_and_corpus_driven_values(self) -> None:
        bad = replace(self.corpus.gates[0], decision='<b>& "quoted" </b>')
        corpus = replace(self.corpus, gates=(bad,) + self.corpus.gates[1:])
        html = render_workcell_studio(corpus)
        self.assertIn("&lt;b&gt;&amp; &quot;quoted&quot; &lt;/b&gt;", html)
        self.assertNotIn("<b>&", html)

        matrix = list(self.corpus.matrix)
        matrix[0] = replace(matrix[0], requirement='<b>& "quoted" </b>', evidence="/script> & <i>")
        interfaces = list(self.corpus.interfaces)
        interfaces[0] = replace(interfaces[0], key_parameter='x < y & "z"')
        gates = list(self.corpus.gates)
        gates[0] = replace(
            gates[0],
            status="signed",
            required_signers=("<i>owner</i>",),
            signed_by=("owner", "independent cost auditor"),
            signed_date="2027-01-15",
        )
        gates[1] = replace(gates[1], status="superseded")
        gates[2] = replace(gates[2], status="withdrawn")
        counts = {"unsigned": 9, "signed": 1, "superseded": 1, "withdrawn": 1}
        html_multi = render_workcell_studio(
            replace(
                self.corpus,
                matrix=tuple(matrix),
                interfaces=tuple(interfaces),
                gates=tuple(gates),
                gate_counts=counts,
                matrix_counts={"MET": 5, "PARTLY": 15, "NOT MET": 8},
                brief_digest="</script> & <b>",
            )
        )
        self.assertIn("&lt;i&gt;owner&lt;/i&gt;", html_multi)
        self.assertIn("<td>owner, independent cost auditor</td>", html_multi)
        self.assertIn('<td class="mono">2027-01-15</td>', html_multi)
        self.assertIn("1 of 12 passed, 9 unsigned, 1 superseded, 1 withdrawn", html_multi)
        self.assertIn("1 of 12 ACMS gates signed, 9 unsigned.", html_multi)
        self.assertIn("The 5 MET rows are narrow design rules", html_multi)
        self.assertIn("\\u003c/script\\u003e", html_multi)

        # Ledger-driven figures
        entries = []
        for entry in self.corpus.ledger:
            if (entry.column, entry.line) == ("owner", "total"):
                entry = replace(entry, amount_30y="999999")
            elif (entry.column, entry.line) == ("owner", "percent_of_conventional"):
                entry = replace(entry, amount_30y="76.47")
            elif (entry.column, entry.line) == ("owner", "multiple_over_floor"):
                entry = replace(entry, amount_30y="16.69")
            elif (entry.column, entry.line) == ("owner", "m1_miss_points"):
                entry = replace(entry, amount_30y="-1.00", amount_60y="-2.00")
            elif (entry.column, entry.line) == ("utility", "m1_miss_points"):
                entry = replace(entry, amount_30y="-1.00", amount_60y="-2.00")
            entries.append(entry)
        html_cost = render_workcell_studio(replace(self.corpus, ledger=tuple(entries)))
        self.assertIn("999,999", html_cost)
        self.assertIn("76.47%", html_cost)
        self.assertIn("16.69x", html_cost)
        self.assertIn("every horizon meets it", html_cost)

    def test_document_headings_and_construction_multiple(self) -> None:
        headings = re.findall(r'<h2[^>]*><span class="num">(\d+)</span>', self.html)
        self.assertEqual(headings, ["01", "02", "03", "04", "05", "06"])
        entries = [
            replace(entry, amount_30y="1.005")
            if (entry.column, entry.line) == ("owner", "phase")
            else replace(entry, amount_30y="1")
            if (entry.column, entry.line) == ("owner", "floor")
            else entry
            for entry in self.corpus.ledger
        ]
        self.assertEqual(replace(self.corpus, ledger=tuple(entries)).construction_multiple(), "1.01")

    def test_generated_file_matches_renderer_and_pythonhashseed_determinism(self) -> None:
        committed = ROOT / WORKCELL_HTML_REL
        self.assertEqual(committed.read_text(encoding="utf-8"), self.html)
        self.assertEqual(self.html, render_workcell_studio(load_corpus(ROOT)))

        with tempfile.TemporaryDirectory() as temp:
            outputs = [Path(temp) / "seed0.html", Path(temp) / "seed42.html"]
            for seed, out in zip(("0", "42"), outputs):
                env = dict(os.environ)
                env["PYTHONPATH"] = str(ROOT / "src")
                env["PYTHONHASHSEED"] = seed
                result = subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "open_construction_equipment",
                        "acms-workcell",
                        "--root",
                        str(ROOT),
                        "--out",
                        str(out),
                    ],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())
            self.assertIn("DOES NOT SERVE", outputs[0].read_text(encoding="utf-8"))

    def test_check_exit_codes_and_safety_guards(self) -> None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src")
        ok_proc = subprocess.run(
            [sys.executable, "-m", "open_construction_equipment", "acms-workcell", "--root", str(ROOT), "--check"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stderr)

        with tempfile.TemporaryDirectory() as temp:
            corpus = replace(self.corpus, root=Path(temp))
            out = Path(temp) / "absent.html"
            ok, path, reason = check_workcell_studio(corpus, out)
            self.assertFalse(ok)
            self.assertEqual(reason, "workcell studio HTML output is missing")
            self.assertFalse(path.exists())

            out_dir = Path(temp) / "outdir"
            out_dir.mkdir()
            with self.assertRaisesRegex(OSError, "not a regular file"):
                write_workcell_studio(corpus, out_dir)
            ok, _, reason = check_workcell_studio(corpus, out_dir)
            self.assertFalse(ok)
            self.assertIn("not a regular file", reason)

            real = Path(temp) / "real.html"
            real.write_text("original\n", encoding="utf-8")
            link = Path(temp) / "link.html"
            link.symlink_to(real)
            with self.assertRaisesRegex(OSError, "symlink"):
                write_workcell_studio(corpus, link)
            self.assertEqual(real.read_text(encoding="utf-8"), "original\n")
            ok, _, reason = check_workcell_studio(corpus, link)
            self.assertFalse(ok)
            self.assertIn("symlink", reason)

            drifted = Path(temp) / "drifted.html"
            drifted.write_text(self.html + "drift\n", encoding="utf-8")
            ok, _, reason = check_workcell_studio(corpus, drifted)
            self.assertFalse(ok)
            self.assertIn("byte mismatch", reason)
            self.assertIn("first diff at byte", reason)

        with redirect_stderr(StringIO()) as stderr:
            self.assertEqual(main(["acms-workcell", "--root", str(ROOT), "--check", "--out", str(ROOT / WORKCELL_HTML_REL)]), 2)
            self.assertIn("--check and --out cannot be combined", stderr.getvalue())

        # Scoped temp root CLI --check drift test (exit 1 without rewriting)
        with tempfile.TemporaryDirectory() as temp:
            scoped = Path(temp) / "repo"
            shutil.copytree(ROOT / "projects/acms01", scoped / "projects/acms01")
            shutil.copytree(ROOT / "projects/bunker01", scoped / "projects/bunker01")
            shutil.copytree(ROOT / "LICENSES", scoped / "LICENSES")
            for rel in (
                "LICENSE",
                "NOTICE.md",
                "hardware/ctl01/design-inputs.json",
                "hardware/ctl01/interface-control.md",
                "docs/decisions/ADR-0001-electric-compact-track-loader.md",
                "docs/decisions/ADR-0002-independent-safety-and-simulation.md",
                "docs/validation-and-release.md",
                "docs/system-architecture.md",
                "docs/fabrication-economics.md",
                "docs/autonomy.md",
                "docs/terminology.md",
                "docs/engineering-status.md",
                "docs/repository-validation.md",
                "docs/references.md",
                "docs/index.html",
                "docs/acms-workcell.html",
                "docs/acms-engineering.html",
                "docs/acms-supply-equipment.html",
                "docs/acms-service-bay.md",
                "docs/acms-room-assembly.md",
                "docs/acms-oce-engineering.md",
                "docs/room-assembly-preview.jpg",
                "docs/service-bay-preview.jpg",
                "docs/service-bay-cutaway.glb",
                "docs/room-assembly.glb",
            ):
                src = ROOT / rel
                dst = scoped / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            drifted_text = (scoped / WORKCELL_HTML_REL).read_text(encoding="utf-8") + "<!-- drift -->\n"
            (scoped / WORKCELL_HTML_REL).write_text(drifted_text, encoding="utf-8")
            drift_proc = subprocess.run(
                [sys.executable, "-m", "open_construction_equipment", "acms-workcell", "--root", str(scoped), "--check"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(drift_proc.returncode, 1)
            self.assertEqual((scoped / WORKCELL_HTML_REL).read_text(encoding="utf-8"), drifted_text)

            # Scoped temp root CLI --check missing (exit 1) and symlink/dangling/directory (exit 2)
            scoped_html = scoped / WORKCELL_HTML_REL
            scoped_html.unlink()
            miss_proc = subprocess.run(
                [sys.executable, "-m", "open_construction_equipment", "acms-workcell", "--root", str(scoped), "--check"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(miss_proc.returncode, 1, miss_proc.stderr)
            self.assertFalse(scoped_html.exists())
            self.assertNotIn("Traceback", miss_proc.stderr)

            real_html = Path(temp) / "real_workcell.html"
            real_html.write_text("preserve\n", encoding="utf-8")
            scoped_html.symlink_to(real_html)
            sym_proc = subprocess.run(
                [sys.executable, "-m", "open_construction_equipment", "acms-workcell", "--root", str(scoped), "--check"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(sym_proc.returncode, 2, sym_proc.stderr)
            self.assertNotIn("Traceback", sym_proc.stderr)

            scoped_html.unlink()
            scoped_html.symlink_to(Path(temp) / "missing_workcell_target.html")
            dangle_proc = subprocess.run(
                [sys.executable, "-m", "open_construction_equipment", "acms-workcell", "--root", str(scoped), "--check"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dangle_proc.returncode, 2, dangle_proc.stderr)
            self.assertNotIn("Traceback", dangle_proc.stderr)

            scoped_html.unlink()
            scoped_html.mkdir()
            dir_proc = subprocess.run(
                [sys.executable, "-m", "open_construction_equipment", "acms-workcell", "--root", str(scoped), "--check"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dir_proc.returncode, 2, dir_proc.stderr)
            self.assertNotIn("Traceback", dir_proc.stderr)

    def test_inline_script_node_check_and_mock_dom_harness(self) -> None:
        if shutil.which("node") is None:
            self.skipTest("node is not available")
        exec_scripts = re.findall(r"<script>(.*?)</script>", self.html, re.S)
        self.assertEqual(len(exec_scripts), 1)
        bundle_match = re.search(r'<script type="application/json" id="acms-bundle">\n(.*?)\n</script>', self.html, re.S)
        self.assertIsNotNone(bundle_match)

        with tempfile.TemporaryDirectory() as temp:
            script_path = Path(temp) / "workcell.js"
            bundle_path = Path(temp) / "bundle.json"
            harness_path = Path(temp) / "harness.js"
            script_path.write_text(exec_scripts[0], encoding="utf-8")
            bundle_path.write_text(bundle_match.group(1), encoding="utf-8")
            harness_path.write_text(_NODE_MOCK_DOM_HARNESS, encoding="utf-8")

            syntax = subprocess.run(["node", "--check", str(script_path)], capture_output=True, text=True, check=False)
            self.assertEqual(syntax.returncode, 0, syntax.stderr)
            dom = subprocess.run(
                ["node", str(harness_path), str(script_path), str(bundle_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dom.returncode, 0, dom.stderr)

    def test_motion_check_empty_obstacles_raises_value_error(self) -> None:
        from open_construction_equipment.acms_workcell_geometry import Box, Motion, Pose

        motion = Motion(Pose((0.0, 0.0, 0.0)), Pose((1.0, 0.0, 0.0)), (Box("p", "part", (0.0, 0.0, 0.0), (0.5, 0.5, 0.5), "m"),))
        with self.assertRaises(ValueError):
            motion.check((), 0.02)

    def test_rotating_motion_check_is_obstacle_order_independent(self) -> None:
        from open_construction_equipment.acms_workcell_geometry import Box, Motion, Pose

        part = Box("part", "Rotating part", (0.0, 0.0, 0.0), (0.01, 0.01, 0.1), "tool")
        b_ref2 = Box("b_ref2", "Reference blocker", (1.033, 0.0, 0.0), (2.0, 2.0, 0.1), "wall")
        b_diag2 = Box("b_diag2", "Diagonal blocker", (1.028, 1.028, 0.0), (2.0, 2.0, 0.1), "wall")
        motion = Motion(Pose((0.0, 0.0, 0.0), 0.0), Pose((0.0, 0.0, 0.0), 90.0), (part,))

        c_ref_first = motion.check((b_ref2, b_diag2), 0.025)
        c_diag_first = motion.check((b_diag2, b_ref2), 0.025)
        self.assertEqual(c_ref_first.status, "held")
        self.assertEqual(c_diag_first.status, "held")
        self.assertEqual(c_ref_first.blocker.id, "b_diag2")
        self.assertEqual(c_diag_first.blocker.id, "b_diag2")
        self.assertAlmostEqual(c_ref_first.lower_m, c_diag_first.lower_m, places=12)
        self.assertAlmostEqual(c_ref_first.witness_m, c_diag_first.witness_m, places=12)

    def test_workcell_studio_responsive_print_noscript_and_relative_out_confinement(self) -> None:
        self.assertIn(".workcell-inputs { gap: .6rem; max-width: 100%; min-width: 0; }", self.html)
        self.assertIn(".workcell select { max-width: 100%; min-width: 0; }", self.html)
        self.assertIn(".workcell-state { min-width: 0; padding: 1.15rem 1.25rem; }", self.html)
        self.assertIn(".workcell-layout { grid-template-columns: minmax(0, 1fr); }", self.html)
        self.assertIn(".table-wrap { overflow: visible; }", self.html)
        self.assertIn("<noscript><style>.workcell-figure canvas{display:none!important;}</style></noscript>", self.html)
        self.assertIn(".workcell noscript a,", self.html)

        with self.assertRaises(OSError):
            write_workcell_studio(self.corpus, out="../escaped-workcell.html")
        ok, _, msg = check_workcell_studio(self.corpus, out="../escaped-workcell.html")
        self.assertFalse(ok)
        self.assertIn("escapes", msg)


if __name__ == "__main__":
    unittest.main()

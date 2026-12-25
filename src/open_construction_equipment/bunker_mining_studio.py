# SPDX-License-Identifier: Apache-2.0
"""Unified Wave 32 Bunker & Mining suite assembler and offline zero-CDN HTML Studio generator.

Generates ``docs/bunker-mining-studio.html`` with exact SHA-256 CSP (script-src & style-src),
pure ASCII, zero external URLs, all 6 dimensioned blueprints (DWG-BM-01..06), and interactive
client-side calculators (CLIENT_PREVIEW_UNREVIEWED) covering multi-scale bunkers, equipment
gap closures, material price sensitivity, spoil stratigraphy/NRV, and dispersed rural logistics.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
from pathlib import Path
from typing import Any

from .acms_io import safe_inline_json
from .bunker_mining_drawings import (
    BUNKER_MINING_DRAWING_FILES,
    render_all_bunker_mining_drawings,
)
from .bunker_mining_economics import (
    MATERIAL_PRICE_REGISTER,
    STRATA_IDS,
    compute_buy_rent_diy_tco,
    compute_scale_material_costs,
    evaluate_all_spoil_combinations,
    evaluate_equipment_roster_and_closures,
)
from .bunker_multiscale import (
    BUNKER_MULTISCALE_SCHEMA_VERSION,
    EXCAVATION_MODES,
    SCALE_IDS,
    model_dispersed_rural_logistics_and_tax,
    size_bunker_scale,
)
from .config import ConfigError
from .engineering import ANALYSIS_STATUS_ID
from .geohazard_rural import reject_private_location_data

BUNKER_MINING_SCHEMA = "open-construction-equipment/bunker-mining/1"
BUNKER_MINING_HTML_REL = "docs/bunker-mining-studio.html"


def build_bunker_mining_bundle(
    *,
    root: Path | None = None,
    scale_filter: str = "all",
    strata_filter: str = "all",
    excavation_mode: str = "benched",
    site_count: int = 3,
    inter_site_spacing_km: float = 100.0,
    catalog_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble the complete deterministic Wave 32 Bunker & Mining engineering suite bundle."""
    if scale_filter != "all" and scale_filter not in SCALE_IDS:
        raise ConfigError(f"unsupported scale filter {scale_filter!r}; expected 'all' or one of {SCALE_IDS}")
    if strata_filter != "all" and strata_filter not in STRATA_IDS:
        raise ConfigError(f"unsupported strata filter {strata_filter!r}; expected 'all' or one of {STRATA_IDS}")
    if excavation_mode not in EXCAVATION_MODES:
        raise ConfigError(f"unsupported excavation_mode {excavation_mode!r}; expected one of {EXCAVATION_MODES}")

    selected_scales = SCALE_IDS if scale_filter == "all" else (scale_filter,)
    selected_strata = STRATA_IDS if strata_filter == "all" else (strata_filter,)

    # Always compute all 4 scales for comparative TCO/blueprints, and record active filters clearly
    scales_all = {
        sid: size_bunker_scale(sid, excavation_mode=excavation_mode)
        for sid in SCALE_IDS
    }
    scales_out = {sid: scales_all[sid] for sid in selected_scales}
    roster_doc = evaluate_equipment_roster_and_closures(root, catalog_report=catalog_report)
    material_rollups = {
        sid: compute_scale_material_costs(scales_all[sid])
        for sid in selected_scales
    }
    tco_doc = compute_buy_rent_diy_tco(scales_all, roster_doc)
    spoil_doc = evaluate_all_spoil_combinations(scales_all, strata_ids=selected_strata)
    logistics_doc = model_dispersed_rural_logistics_and_tax(
        scales_all,
        site_count=site_count,
        inter_site_spacing_km=inter_site_spacing_km,
    )

    result = {
        "schema": BUNKER_MINING_SCHEMA,
        "schemaVersion": BUNKER_MULTISCALE_SCHEMA_VERSION,
        "status": "SIMULATED_UNREVIEWED",
        "analysisStatus": ANALYSIS_STATUS_ID,
        "acceptanceStatus": "NOT_ASSESSED",
        "reviewStatus": "UNREVIEWED",
        "simulationOnly": True,
        "synthetic": True,
        "physicalValidationPerformed": False,
        "constructionAuthorized": False,
        "fabricationRelease": False,
        "quotesObtained": False,
        "procurementAuthorized": False,
        "occupancyAuthorized": False,
        "locationDataRetained": False,
        "unitSystem": "SI",
        "currency": "USD_SYNTHETIC_UNQUOTED",
        "activeFilters": {
            "scaleFilter": scale_filter,
            "strataFilter": strata_filter,
            "excavationMode": excavation_mode,
            "siteCount": site_count,
            "interSiteSpacing_km": round(float(inter_site_spacing_km), 1),
        },
        "bunker01PreservationBoundary": {
            "legacyBunker01Unmodified": True,
            "legacyBunker01NonHabitable": True,
            "legacyHumanGatesUnresolved": 15,
            "statement": (
                "Legacy projects/bunker01/ inputs, default oce bunker 5-artifact outputs, and downstream "
                "operating-handoff / operating-cycles / settlement-001..007 pins remain strictly untouched."
            ),
        },
        "bunkerScales": scales_out,
        "equipmentAndMaintenance": roster_doc,
        "materialPriceRegister": {
            "currency": "USD_SYNTHETIC_UNQUOTED",
            "quotesObtained": False,
            "itemCount": len(MATERIAL_PRICE_REGISTER),
            "items": list(MATERIAL_PRICE_REGISTER),
            "scaleCostRollups": material_rollups,
        },
        "tcoAnalysis": tco_doc,
        "spoilEconomics": spoil_doc,
        "dispersedRuralLogisticsAndTax": logistics_doc,
        "drawingFiles": list(BUNKER_MINING_DRAWING_FILES),
        "notice": (
            "CONCEPT ONLY (SIMULATED_UNREVIEWED): Pure-stdlib AI-authored engineering trade-study; "
            "zero supplier quotes, zero geotechnical/structural/mining validation, zero occupancy or "
            "construction authority, and zero concealment or tax-evasion guidance."
        ),
    }
    reject_private_location_data(result, "bunkerMiningResult")
    return result


def serialize_bunker_mining_json(bundle: dict[str, Any]) -> str:
    reject_private_location_data(bundle, "bunkerMiningResult")
    text = json.dumps(bundle, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n"
    if not text.isascii():
        raise ConfigError("bunker-mining JSON output must remain pure ASCII")
    reject_private_location_data(text, "bunkerMiningJson")
    return text


def _sha256_sri(text: str) -> str:
    digest = hashlib.sha256(text.encode("ascii")).digest()
    return "sha256-" + base64.b64encode(digest).decode("ascii")


_STUDIO_CSS = """
:root {
  --bg: #0c1219;
  --panel: #131d27;
  --panel-alt: #192634;
  --border: #2a3b4d;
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
a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
.wrap { max-width: 1360px; margin: 0 auto; padding: 20px; }
header.hero {
  background: linear-gradient(135deg, #162434 0%, #0e161f 100%);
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
h1 { margin: 10px 0 8px; font-size: 25px; line-height: 1.2; }
h2 { margin: 0 0 12px; font-size: 18px; color: var(--accent); }
h3 { margin: 14px 0 8px; font-size: 15px; color: var(--ink); }
.sub { color: var(--muted); margin: 0 0 12px; font-size: 14px; }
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
  background: var(--panel);
}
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
  background: #17344b;
  border-color: var(--accent);
  color: #e0f2fe;
}
.panel {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 16px 18px;
  margin-bottom: 16px;
}
.panel[hidden] { display: none; }
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
  gap: 10px;
  margin: 12px 0;
}
.kpi {
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
}
.kpi-lbl { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
.kpi-val { font-size: 18px; font-family: var(--mono); font-weight: 700; color: var(--ink); margin-top: 4px; }
.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  align-items: center;
  background: var(--panel-alt);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 14px;
}
.controls label { font-size: 13px; color: var(--muted); display: flex; align-items: center; gap: 8px; }
select, input[type="range"] {
  background: var(--bg);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 5px 8px;
  font-family: var(--mono);
  font-size: 12px;
}
.readout {
  font-family: var(--mono);
  font-size: 12.5px;
  background: #0d1a24;
  border: 1px solid #1e3a52;
  border-radius: 6px;
  padding: 10px 12px;
  margin: 10px 0;
  color: #bae6fd;
}
.table-wrap { overflow-x: auto; margin: 10px 0; }
table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
th, td { border: 1px solid var(--border); padding: 7px 9px; text-align: left; vertical-align: top; }
th { background: #182532; color: #cbd5e1; font-weight: 600; }
.num { font-family: var(--mono); text-align: right; white-space: nowrap; }
.mono { font-family: var(--mono); }
.ok { color: var(--ok); font-weight: 700; }
.warn { color: var(--warn); font-weight: 700; }
.bad { color: var(--bad); font-weight: 700; }
.svg-frame {
  background: #0c1219;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 8px;
  margin: 12px 0;
  overflow-x: auto;
}
.svg-frame svg { width: 100%; height: auto; display: block; }
footer.foot {
  margin-top: 20px;
  padding: 14px 16px;
  border-top: 1px solid var(--border);
  font-size: 12px;
  color: var(--muted);
}
@media print {
  body { background: #ffffff; color: #0f172a; }
  .tabs, .controls { display: none; }
  .panel[hidden] { display: block !important; }
  .panel, header.hero { border: 1px solid #94a3b8; background: #ffffff; color: #0f172a; }
  th { background: #e2e8f0; color: #0f172a; }
}
""".strip()

_STUDIO_JS = """
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("bm-data").textContent);

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    }
    if (text !== undefined && text !== null) { n.textContent = String(text); }
    return n;
  }
  function clear(node) {
    while (node && node.firstChild) { node.removeChild(node.firstChild); }
  }
  function fmtUsd(v) {
    var num = Number(v);
    if (!Number.isFinite(num)) { return "$0"; }
    var sign = num < 0 ? "-" : "";
    return sign + "$" + Math.round(Math.abs(num)).toLocaleString("en-US");
  }
  function fmtNum(v, d) {
    var num = Number(v);
    return Number.isFinite(num) ? num.toFixed(d === undefined ? 1 : d) : "0";
  }

  // Accessible tab switching
  var tabBtns = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  function activateTab(panelId) {
    tabBtns.forEach(function (btn) {
      var target = btn.getAttribute("aria-controls");
      var active = target === panelId;
      btn.setAttribute("aria-selected", active ? "true" : "false");
      var panel = document.getElementById(target);
      if (panel) { panel.hidden = !active; }
    });
  }
  tabBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activateTab(btn.getAttribute("aria-controls"));
    });
  });

  // Tab 1: Multi-Scale Bunker Selector & Code-Gated Habitable Study
  var scaleSel = document.getElementById("bm-scale-select");
  function renderScaleTab() {
    var sid = scaleSel.value;
    var sc = DATA.bunkerScales[sid];
    if (!sc) { return; }
    var g = sc.geometry, e = sc.earthworks, s = sc.structuralAndEnvelopeQuantities, eq = sc.equipmentReachAndDuty, h = sc.habitableCodeGateStudy;
    var kpiHost = document.getElementById("bm-scale-kpis");
    clear(kpiHost);
    [
      ["Internal Floor Area", fmtNum(g.internalFloorArea_m2, 0) + " m2 (" + g.levels + "L)"],
      ["Excavation Cut Depth", fmtNum(g.excavationDepth_m, 2) + " m (" + sc.excavationMode + ")"],
      ["Bank / Loose Spoil", fmtNum(e.bankExcavationVolume_m3, 0) + " / " + fmtNum(e.looseSpoilVolume_m3, 0) + " m3"],
      ["Concrete (w/ 5% waste)", fmtNum(s.concreteGrossWithWaste_m3, 1) + " m3"],
      ["Rebar / PT Equiv.", fmtNum(s.rebarConventional_t, 2) + " t / " + fmtNum(s.ptStrandAcmsV2Equivalent_t, 2) + " t"],
      ["Helical Uplift Anchors", String(s.helicalUpliftAnchorCount) + "x @ 125.1 kN (SF " + fmtNum(s.upliftSafetyFactorAnchorsOnly, 2) + ")"],
      ["OCE-EXC-DEEP-01 Fit", eq.oceExcDeep01CoversSingleBench ? "SINGLE-BENCH OK" : "STAGED RAMP REQ."],
      ["Habitability Gate", h.applicable ? "CODE-GATED STUDY (CO UNRESOLVED)" : "NON-HABITABLE UTILITY ONLY"]
    ].forEach(function (pair) {
      var box = el("div", { class: "kpi" });
      box.appendChild(el("div", { class: "kpi-lbl" }, pair[0]));
      box.appendChild(el("div", { class: "kpi-val" }, pair[1]));
      kpiHost.appendChild(box);
    });

    var habBox = document.getElementById("bm-habitable-readout");
    if (h.applicable) {
      habBox.textContent = "[CLIENT_PREVIEW_UNREVIEWED] " + sc.title + " | Dual remote egress min separation: " +
        h.dualRemoteEgress.minExitSeparationUnsprinklered_m + " m (unsprinklered) / " +
        h.dualRemoteEgress.minExitSeparationSprinklered_m + " m (sprinklered) | Outdoor air: " +
        h.ventilationAndDehumidification.continuousOutdoorAir_L_per_s + " L/s | Dehumidification: " +
        h.ventilationAndDehumidification.dehumidificationCapacity_L_per_day + " L/day | 72h LFP backup: " +
        h.emergencyPowerAndWaterSanitation.lfpBackup72hNominal_kWh + " kWh (" +
        h.emergencyPowerAndWaterSanitation.lfp30kWhPacksRequired + "x 30 kWh packs) | CO/AHJ: UNRESOLVED.";
    } else {
      habBox.textContent = "[CLIENT_PREVIEW_UNREVIEWED] " + sc.title + " | " + h.notice;
    }

    var tbody = document.getElementById("bm-hab-gates-tbody");
    clear(tbody);
    (h.requiredCodeGates || []).forEach(function (gt) {
      var tr = el("tr");
      tr.appendChild(el("td", { class: "mono" }, gt.gateId));
      tr.appendChild(el("td", null, gt.topic));
      tr.appendChild(el("td", null, gt.requirement));
      tr.appendChild(el("td", { class: "warn mono" }, gt.status));
      tbody.appendChild(tr);
    });
    if (!h.requiredCodeGates || h.requiredCodeGates.length === 0) {
      var tr0 = el("tr");
      tr0.appendChild(el("td", { class: "mono" }, "BG-001..015"));
      tr0.appendChild(el("td", null, "Non-Habitable Utility Enclosure Baseline"));
      tr0.appendChild(el("td", null, "MINI_12M2 matches BUNKER-01 non-habitable utility scope; habitation/sleeping prohibited."));
      tr0.appendChild(el("td", { class: "warn mono" }, "15 BG GATES UNRESOLVED"));
      tbody.appendChild(tr0);
    }
  }
  scaleSel.addEventListener("change", renderScaleTab);

  // Tab 2: Equipment Roster & Gap Closures
  function renderFleetTab() {
    var em = DATA.equipmentAndMaintenance;
    var tbody = document.getElementById("bm-fleet-tbody");
    clear(tbody);
    em.roster.forEach(function (r) {
      var tr = el("tr");
      tr.appendChild(el("td", { class: "mono" }, r.equipmentId));
      tr.appendChild(el("td", null, r.name));
      tr.appendChild(el("td", { class: "mono" }, r.category));
      tr.appendChild(el("td", { class: "num" }, fmtNum(r.diyCatalogMass_kg, 0) + " kg"));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(r.diySyntheticPartCost_USD)));
      tr.appendChild(el("td", { class: "num" }, r.commercialBuyProxy_USD ? fmtUsd(r.commercialBuyProxy_USD) : "TBD"));
      tr.appendChild(el("td", { class: "num" }, r.wearAndMaint_USD_per_oph ? ("$" + fmtNum(r.wearAndMaint_USD_per_oph, 1) + "/h") : "N/A"));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(r.catalog10YrWearCost_USD) + " (" + r.lfpBattery10YrReplacements + " bat)"));
      tbody.appendChild(tr);
    });
  }

  // Tab 3: Material Price Sensitivity & Multi-Site Buy/Rent/DIY TCO
  var priceBandSel = document.getElementById("bm-price-band");
  var tcoScaleSel = document.getElementById("bm-tco-scale");
  var tcoSitesSlider = document.getElementById("bm-tco-sites");
  function renderMaterialsAndTco() {
    var band = priceBandSel.value;
    var matBody = document.getElementById("bm-mat-tbody");
    clear(matBody);
    DATA.materialPriceRegister.items.forEach(function (it) {
      var tr = el("tr");
      tr.appendChild(el("td", { class: "mono" }, it.materialCode));
      tr.appendChild(el("td", null, it.name));
      tr.appendChild(el("td", { class: "mono" }, it.unit));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(it.low_USD)));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(it.mid_USD)));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(it.high_USD)));
      tr.appendChild(el("td", null, it.basis));
      matBody.appendChild(tr);
    });

    var sid = tcoScaleSel.value;
    var nSites = Number(tcoSitesSlider.value);
    document.getElementById("bm-tco-sites-val").textContent = String(nSites) + " site(s)";
    var roll = DATA.materialPriceRegister.scaleCostRollups[sid];
    var comp = DATA.tcoAnalysis.scaleComparisons.filter(function (c) { return c.scaleId === sid; })[0];
    if (!roll || !comp) { return; }
    var matVal = band === "low" ? roll.totals.low_USD : (band === "high" ? roll.totals.high_USD : roll.totals.mid_USD);
    var ophSite = comp.operatingHoursPerBuild;
    var totalOph = ophSite * nSites;
    var earth = DATA.tcoAnalysis.earthmovingCoreSummary;
    var quarry = DATA.tcoAnalysis.surfaceQuarryTrainSummary;
    var incQ = sid === "MANSION_600M2_1L" || sid === "MANSION_600M2_2L";
    var omH = earth.combinedOmAndEnergy_USD_per_h + (incQ ? quarry.combinedOmAndEnergy_USD_per_h * 0.55 : 0);
    var rentWk = earth.weeklyRental_USD + (incQ ? quarry.weeklyRental_USD : 0);
    var buyNet = comp.commercialFleetCapex_USD * 0.65 + totalOph * omH + nSites * 2400;
    var rentTot = nSites * (comp.weeksPerBuild * rentWk + 2200) + totalOph * (omH * 0.35);
    var diyNet = comp.diyOpenHardwareCapexInclTooling_USD * 0.75 + totalOph * omH + nSites * 2400;
    var diyBeTxt = comp.diyVsRentBreakevenBuilds === null ? "N/A" : (comp.diyVsRentBreakevenBuilds + " builds");
    document.getElementById("bm-tco-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + sid + " x " + nSites + " site(s) | Materials (" + band.toUpperCase() + "): " +
      fmtUsd(matVal) + "/site (" + fmtUsd(matVal * nSites) + " total) | Fleet TCO -> Rent: " + fmtUsd(rentTot) +
      " | Commercial Buy Net: " + fmtUsd(buyNet) + " | DIY Open-Hardware Net: " + fmtUsd(diyNet) +
      " (DIY beats Rent @ " + diyBeTxt + "; quotesObtained: false).";
  }
  priceBandSel.addEventListener("change", renderMaterialsAndTco);
  tcoScaleSel.addEventListener("change", renderMaterialsAndTco);
  tcoSitesSlider.addEventListener("input", renderMaterialsAndTco);

  // Tab 4: Excavated Spoil Stratigraphy, Sellable % / Mass & 0-100 km Haul NRV
  var spScaleSel = document.getElementById("bm-spoil-scale");
  var spStrataSel = document.getElementById("bm-spoil-strata");
  var spHaulSlider = document.getElementById("bm-spoil-haul");
  function renderSpoilTab() {
    var sid = spScaleSel.value;
    var stid = spStrataSel.value;
    var distKm = Number(spHaulSlider.value);
    document.getElementById("bm-spoil-haul-val").textContent = String(distKm) + " km";
    var strataMap = DATA.spoilEconomics.matrixByScaleAndStrata[sid];
    var doc = strataMap ? strataMap[stid] : null;
    if (!doc) { return; }
    var vm = doc.volumesAndMasses;
    var ec = doc.economicsSummary_USD;
    var freightUsd = vm.offSiteSellable_t * distKm * 0.24;
    var procLoadUsd = vm.offSiteSellable_t * ec.processingAndLoading_USD_per_t;
    var offsiteNrv = ec.offSiteGrossFobMid_USD - procLoadUsd - freightUsd;
    var tipHaulUsd = vm.disposalTippingWaste_t * 20.0 * 0.24;
    var combinedNet = ec.internalReuseAvoidedImportValue_USD + offsiteNrv - ec.disposalTippingFees_USD - tipHaulUsd;

    var beHaulTxt = ec.offSiteSaleBreakevenHaulDistance_km === null
      ? "N/A (0 sellable)"
      : (ec.offSiteSaleBreakevenHaulDistance_km + " km");
    var deficitTxt = vm.importedBackfillDeficit_t > 0
      ? (" | Imported Backfill Deficit: " + fmtNum(vm.importedBackfillDeficit_t, 0) + " t")
      : "";
    document.getElementById("bm-spoil-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + sid + " in " + doc.strataTitle + " @ " + distKm + " km haul | " +
      "Wet Mass: " + fmtNum(vm.inSituWetMass_t, 0) + " t (" + fmtNum(vm.inSituBankVolume_m3, 0) + " m3 bank -> " +
      fmtNum(vm.looseExcavatedVolume_m3, 0) + " m3 loose) | On-Site Reuse: " + fmtNum(vm.internalOnSiteReuse_pct, 1) +
      "% (" + fmtNum(vm.internalOnSiteReuse_t, 0) + " t, avoids " + fmtUsd(ec.internalReuseAvoidedImportValue_USD) +
      ") | Off-Site Sellable: " + fmtNum(vm.offSiteSellable_pct, 1) + "% (" + fmtNum(vm.offSiteSellable_t, 0) +
      " t, NRV " + fmtUsd(offsiteNrv) + ", BE haul " + beHaulTxt + ") | " +
      "Tipping Waste: " + fmtNum(vm.disposalTippingWaste_pct, 1) + "% (" + fmtUsd(-ec.disposalTippingFees_USD) +
      ")" + deficitTxt + " | Combined Net: " + fmtUsd(combinedNet) + ".";
    document.getElementById("bm-spoil-honest").textContent =
      "Geohazard/Exclusion: " + doc.geohazardAndExclusionNote + " | Ore Incidence: " + doc.honestMineralIncidenceNote;

    var tbody = document.getElementById("bm-spoil-tbody");
    clear(tbody);
    doc.sellableCommodityBreakdown.forEach(function (g) {
      var tr = el("tr");
      tr.appendChild(el("td", null, g.name));
      tr.appendChild(el("td", { class: "num" }, fmtNum(g.grossExcavated_t, 1) + " t"));
      tr.appendChild(el("td", { class: "num" }, fmtNum(g.onSiteReused_t, 1) + " t"));
      tr.appendChild(el("td", { class: "num" }, fmtNum(g.offSiteSellable_t, 1) + " t"));
      tr.appendChild(el("td", { class: "num" }, fmtNum(g.offSiteSellablePctOfTotal, 1) + "%"));
      tr.appendChild(el("td", { class: "num" }, "$" + fmtNum(g.fobMidPrice_USD_per_t, 2) + "/t"));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(g.grossFobMidValue_USD)));
      tbody.appendChild(tr);
    });
  }
  spScaleSel.addEventListener("change", renderSpoilTab);
  spStrataSel.addEventListener("change", renderSpoilTab);
  spHaulSlider.addEventListener("input", renderSpoilTab);

  // Tab 5: Dispersed Rural Logistics & Honest Unincorporated Property-Tax Sensitivity
  var dispSitesSlider = document.getElementById("bm-disp-sites");
  var dispKmSlider = document.getElementById("bm-disp-km");
  var taxScaleSel = document.getElementById("bm-tax-scale");
  function renderLogisticsAndTax() {
    var n = Number(dispSitesSlider.value);
    var km = Number(dispKmSlider.value);
    var sid = taxScaleSel.value;
    document.getElementById("bm-disp-sites-val").textContent = String(n) + (n === 1 ? " site" : " sites");
    document.getElementById("bm-disp-km-val").textContent = String(km) + " km";
    var dl = DATA.dispersedRuralLogisticsAndTax;
    var hops = n + 1;
    var earthMob = hops * 3 * (dl.loadUnloadFixed_USD + dl.lowboyRate_USD_per_km * km);
    var quarryMob = hops * 7 * (dl.loadUnloadFixed_USD + 45.0 + dl.lowboyRate_USD_per_km * km);
    var trailers = Math.max(1, Math.ceil(n / 2));
    document.getElementById("bm-disp-readout").textContent =
      "[CLIENT_PREVIEW_UNREVIEWED] " + n + " dispersed rural sites spaced " + km + " km apart (" + hops +
      " fleet hops) | Earthmoving Mob: " + fmtUsd(earthMob) + " (" + fmtUsd(earthMob / n) +
      "/site) | With Quarry Train: " + fmtUsd(quarryMob) + " (" + fmtUsd(quarryMob / n) +
      "/site) | Recommended 18 kWp / 240 kWh Mobile Solar Charging Trailers: " + trailers + ".";

    var taxEntry = dl.unincorporatedPropertyTaxSensitivity.scaleTaxSensitivity.filter(function (x) {
      return x.scaleId === sid;
    })[0];
    if (!taxEntry) { return; }
    var tBody = document.getElementById("bm-tax-tbody");
    clear(tBody);
    taxEntry.bands.forEach(function (b) {
      var tr = el("tr");
      tr.appendChild(el("td", null, b.label));
      tr.appendChild(el("td", { class: "num" }, fmtNum(b.effectiveMillageRate_pct, 2) + "%"));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(b.annualTaxAt100PctAssessment_USD)));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(b.annualTaxAt100PctAssessment_USD * n)));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(b.tenYearCumulativeAt100Pct_USD * n)));
      tr.appendChild(el("td", { class: "num" }, fmtUsd(b.thirtyYearCumulativeAt100Pct_USD * n)));
      tBody.appendChild(tr);
    });
  }
  dispSitesSlider.addEventListener("input", renderLogisticsAndTax);
  dispKmSlider.addEventListener("input", renderLogisticsAndTax);
  taxScaleSel.addEventListener("change", renderLogisticsAndTax);

  // Initial render
  activateTab("tab-bunkers");
  renderScaleTab();
  renderFleetTab();
  renderMaterialsAndTco();
  renderSpoilTab();
  renderLogisticsAndTax();
})();
""".strip()


def render_bunker_mining_studio_html(
    bundle: dict[str, Any],
    out_path: Path | None = None,
    *,
    drawings: dict[str, str] | None = None,
) -> str:
    """Render deterministic pure-ASCII zero-CDN 5-tab interactive HTML studio with exact SHA-256 CSP."""
    del out_path  # Deterministic output independent of host path
    reject_private_location_data(bundle, "bunkerMiningResult")
    drawings = drawings if drawings is not None else render_all_bunker_mining_drawings(bundle)
    css_sri = _sha256_sri(_STUDIO_CSS)
    js_sri = _sha256_sri(_STUDIO_JS)
    csp = (
        "default-src 'none'; "
        f"style-src '{css_sri}'; "
        f"script-src '{js_sri}'; "
        "img-src 'self' data:; "
        "base-uri 'none'; form-action 'none';"
    )
    data_json = safe_inline_json(bundle)

    # Pre-render static lawful sale channels, compliance gates, bridge screening & AHJ checklist rows
    esc = html.escape

    def _render_options(items: tuple[tuple[str, str], ...], allowed: set[str], preferred: str) -> str:
        filtered = [(val, lbl) for val, lbl in items if val in allowed]
        if not filtered:
            filtered = list(items)
        chosen = preferred if any(val == preferred for val, _ in filtered) else filtered[0][0]
        return "\n            ".join(
            f'<option value="{esc(val)}"{" selected" if val == chosen else ""}>{esc(lbl)}</option>'
            for val, lbl in filtered
        )

    scale_keys = set(bundle["bunkerScales"].keys())
    rollup_keys = set(bundle["materialPriceRegister"]["scaleCostRollups"].keys())
    spoil_matrix = bundle["spoilEconomics"]["matrixByScaleAndStrata"]
    spoil_scale_keys = set(spoil_matrix.keys())
    spoil_strata_keys = set(next(iter(spoil_matrix.values())).keys()) if spoil_matrix else set()
    tax_scale_keys = {
        x["scaleId"] for x in bundle["dispersedRuralLogisticsAndTax"]["unincorporatedPropertyTaxSensitivity"]["scaleTaxSensitivity"]
    }
    scale_opts_bunkers = _render_options(
        (
            ("MINI_12M2", "MINI_12M2 (12 m2 Non-Habitable Utility)"),
            ("MEDIUM_100M2", "MEDIUM_100M2 (100 m2 Code-Gated Study)"),
            ("MANSION_600M2_1L", "MANSION_600M2_1L (600 m2 1-Level + 2.0m Gallery)"),
            ("MANSION_600M2_2L", "MANSION_600M2_2L (600 m2 2-Level + Lift & 2 Stairs)"),
        ),
        scale_keys,
        "MANSION_600M2_1L",
    )
    scale_opts_tco = _render_options(
        (
            ("MINI_12M2", "MINI_12M2"),
            ("MEDIUM_100M2", "MEDIUM_100M2"),
            ("MANSION_600M2_1L", "MANSION_600M2_1L"),
            ("MANSION_600M2_2L", "MANSION_600M2_2L"),
        ),
        rollup_keys,
        "MEDIUM_100M2",
    )
    scale_opts_spoil = _render_options(
        (
            ("MINI_12M2", "MINI_12M2 (12 m2)"),
            ("MEDIUM_100M2", "MEDIUM_100M2 (100 m2)"),
            ("MANSION_600M2_1L", "MANSION_600M2_1L (600 m2 1L)"),
            ("MANSION_600M2_2L", "MANSION_600M2_2L (600 m2 2L)"),
        ),
        spoil_scale_keys,
        "MANSION_600M2_1L",
    )
    strata_opts_spoil = _render_options(
        (
            ("STRATA_GLACIAL_ALLUVIAL", "Glacial / Alluvial Sand & Gravel"),
            ("STRATA_LIMESTONE_BENCH", "Competent Limestone Bench"),
            ("STRATA_GRANITE_BASALT", "Hard Granite / Basalt Bedrock"),
            ("STRATA_MIDWEST_CLAY_LOAM", "Midwest Silty Clay & Loam"),
            ("STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION", "Karst / Expansive Clay / Peat (Exclusion)"),
            ("STRATA_MINERALIZED_BELT_HONEST", "Mineralized Belt (Honest Assay-Gated)"),
        ),
        spoil_strata_keys,
        "STRATA_LIMESTONE_BENCH",
    )
    scale_opts_tax = _render_options(
        (
            ("MINI_12M2", "MINI_12M2 ($38k proxy)"),
            ("MEDIUM_100M2", "MEDIUM_100M2 ($225k proxy)"),
            ("MANSION_600M2_1L", "MANSION_600M2_1L ($1.15M proxy)"),
            ("MANSION_600M2_2L", "MANSION_600M2_2L ($1.32M proxy)"),
        ),
        tax_scale_keys,
        "MEDIUM_100M2",
    )
    channels_rows = "\n".join(
        f'<tr><td class="mono">{esc(c["channelId"])}</td><td>{esc(c["name"])}</td>'
        f'<td class="num">{c["minLot_t"]:.0f} t</td><td class="num">{c["netRealizationPctOfRetail"]:.0f}%</td>'
        f'<td>{esc("; ".join(c["qualificationGates"]))}</td><td>{esc(c["notes"])}</td></tr>'
        for c in bundle["spoilEconomics"]["lawfulSaleChannels"]
    )
    spoil_gate_rows = "\n".join(
        f'<tr><td class="mono">{esc(g["gateId"])}</td><td>{esc(g["topic"])}</td><td>{esc(g["requirement"])}</td>'
        f'<td class="warn mono">{esc(g["status"])}</td></tr>'
        for g in bundle["spoilEconomics"]["complianceGates"]
    )
    bridge_rows = "\n".join(
        f'<tr><td class="mono">{esc(b["equipmentId"])}</td><td class="num">{b["machineMass_t"]:.1f} t</td>'
        f'<td class="num">{b["transportWidth_m"]:.2f} m</td><td class="num">{b["grossCombinationMass_t"]:.1f} t</td>'
        f'<td class="{"ok" if b["passesPostedRuralBridgeLimit"] else "warn"} mono">'
        f'{esc("PASS <=20t" if b["passesPostedRuralBridgeLimit"] else "MITIGATE >20t")}</td>'
        f'<td>{esc(b["mitigationIfOverBridgeLimit"])}</td></tr>'
        for b in bundle["dispersedRuralLogisticsAndTax"]["bridgeAndAxleScreening"]
    )
    ahj_rows = "\n".join(
        f'<tr><td class="mono">{esc(a["checkId"])}</td><td>{esc(a["authority"])}</td><td>{esc(a["scope"])}</td>'
        f'<td class="warn mono">{esc(a["finding"])}</td></tr>'
        for a in bundle["dispersedRuralLogisticsAndTax"]["unincorporatedPropertyTaxSensitivity"]["lawfulAhjChecklist"]
    )
    legal_reality = esc(
        bundle["dispersedRuralLogisticsAndTax"]["unincorporatedPropertyTaxSensitivity"]["legalRealitySummary"]
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="ascii">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<title>OCE Wave 32 - Multi-Scale Bunker, Mining, Spoil &amp; Rural Logistics Studio (Concept Only)</title>
<style>{_STUDIO_CSS}</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <span class="eyebrow">OPEN CONSTRUCTION EQUIPMENT | WAVE 32 | SIMULATED_UNREVIEWED</span>
    <h1>Multi-Scale Bunker Blueprints, Quarry &amp; Underground Mining Fleet, Spoil Economics &amp; Rural Logistics Studio</h1>
    <p class="sub">Pure-stdlib deterministic SI engineering explorer covering 12 m2 mini, 100 m2 medium, and 600 m2 single/two-level mansion bunkers; 27-machine catalog (incl. OCE-EXC-DEEP-01, surface quarry train &amp; compact underground mining); low/mid/high material price lists &amp; fixed maintenance schedules; excavated spoil sellability (0-100 km NRV); and dispersed unincorporated logistics + honest U.S. property-tax sensitivity.</p>
    <div class="banner">CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT_ASSESSED): physicalValidationPerformed=false, constructionAuthorized=false, fabricationRelease=false, quotesObtained=false, occupancyAuthorized=false. Legacy BUNKER-01 remains strictly non-habitable with all 15 BG-001..BG-015 gates unresolved. Zero concealment or tax-evasion advice.</div>
    <nav class="nav-links" aria-label="Studio navigation">
      <a href="index.html">3D Showroom &amp; Concept Explorer (27 Equipment)</a>
      <a href="acms-v2-machines.html">ACMS-V2 Machine-First Studio (V3 Fixed)</a>
      <a href="acms-supply-equipment.html">ACMS-01 Supply &amp; Equipment Studio</a>
    </nav>
  </header>

  <noscript>
    <div class="banner">JavaScript is disabled. All six dimensioned engineering blueprints (DWG-BM-01..06), lawful sale channel tables, rural bridge screening, and AHJ compliance checklists remain visible below.</div>
  </noscript>

  <main id="main-content">
    <div class="tabs" role="tablist" aria-label="Bunker and Mining Engineering Sections">
      <button type="button" class="tab-btn" id="btn-bunkers" role="tab" aria-selected="true" aria-controls="tab-bunkers">1. Multi-Scale Bunker Blueprints</button>
      <button type="button" class="tab-btn" id="btn-fleet" role="tab" aria-selected="false" aria-controls="tab-fleet">2. Earthmoving, Quarry &amp; Mining Fleet</button>
      <button type="button" class="tab-btn" id="btn-materials" role="tab" aria-selected="false" aria-controls="tab-materials">3. Material Prices, Maint &amp; TCO</button>
      <button type="button" class="tab-btn" id="btn-spoil" role="tab" aria-selected="false" aria-controls="tab-spoil">4. Spoil Sellability &amp; Sale Channels</button>
      <button type="button" class="tab-btn" id="btn-logistics" role="tab" aria-selected="false" aria-controls="tab-logistics">5. Rural Logistics &amp; Tax Sensitivity</button>
    </div>

    <section class="panel" id="tab-bunkers" role="tabpanel" aria-labelledby="btn-bunkers">
      <h2>1. Multi-Scale Parametric Bunker Blueprints &amp; Code-Gated Habitable Study</h2>
      <div class="controls">
        <label for="bm-scale-select">Bunker Scale Preset:
          <select id="bm-scale-select">
            {scale_opts_bunkers}
          </select>
        </label>
      </div>
      <div class="kpi-grid" id="bm-scale-kpis"></div>
      <div class="readout" id="bm-habitable-readout" aria-live="polite"></div>
      <h3>DWG-BM-01: Comparative Dimensioned Plans (12 / 100 / 600 m2 1L &amp; 2L)</h3>
      <div class="svg-frame">{drawings["DWG-BM-01-bunker-multiscale-plans.svg"]}</div>
      <h3>DWG-BM-02: Vertical Cross-Section, Benched vs. Shored Cut, Waterproofing &amp; Excavator Reach Overlay</h3>
      <div class="svg-frame">{drawings["DWG-BM-02-bunker-sections-and-shoring.svg"]}</div>
      <h3>Explicitly Code-Gated Habitable-Dwelling Permit Checklist (All Gates Unresolved)</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Gate ID</th><th scope="col">Code Topic</th><th scope="col">Required Engineering &amp; Inspection Scope</th><th scope="col">Status</th></tr></thead>
          <tbody id="bm-hab-gates-tbody"></tbody>
        </table>
      </div>
    </section>

    <section class="panel" id="tab-fleet" role="tabpanel" aria-labelledby="btn-fleet">
      <h2>2. Bunker Earthmoving, Surface Quarry &amp; Underground Mining Fleet</h2>
      <p class="sub">Closes OCE-EXC-01's 1.15 m depth and 56.96 kWh energy shortfalls via OCE-EXC-DEEP-01 (4.85 m depth / 120 kWh LFP / 91.8 kWh usable), resolves OCE-HAUL-01 &amp; OCE-COMP-01 spec gaps, resolves the M-EARTH vs. EXC-01 deep-pit contradiction, and integrates 8 new machines into the 27-equipment catalog &amp; 3D Showroom.</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Equipment ID</th><th scope="col">Machine Name</th><th scope="col">Category</th><th scope="col">DIY Mass</th><th scope="col">DIY Parts (Syn.)</th><th scope="col">Comm. Buy Proxy</th><th scope="col">Wear/Maint ($/h)</th><th scope="col">10-Yr Wear (Fixed LFP)</th></tr></thead>
          <tbody id="bm-fleet-tbody"></tbody>
        </table>
      </div>
      <h3>DWG-BM-03: Bunker Earthmoving Fleet Dimensioned Orthographic Blueprints</h3>
      <div class="svg-frame">{drawings["DWG-BM-03-earthmoving-fleet-orthographics.svg"]}</div>
      <h3>DWG-BM-04: Surface Quarry &amp; Aggregate/Spoil Processing Flowsheet &amp; Silhouettes</h3>
      <div class="svg-frame">{drawings["DWG-BM-04-surface-quarry-and-processing-flow.svg"]}</div>
      <h3>DWG-BM-05: Compact Underground Hard-Rock Mining Suite &amp; 3.5 x 3.5 m Adit Blueprint</h3>
      <div class="svg-frame">{drawings["DWG-BM-05-underground-mining-and-adit-blueprint.svg"]}</div>
    </section>

    <section class="panel" id="tab-materials" role="tabpanel" aria-labelledby="btn-materials">
      <h2>3. Civil/Bunker/Mining Material Price Lists, Maintenance &amp; Buy-vs-Rent-vs-DIY TCO</h2>
      <div class="controls">
        <label for="bm-price-band">Material Price Band:
          <select id="bm-price-band">
            <option value="low">Low Sensitivity</option>
            <option value="mid" selected>Mid Sensitivity</option>
            <option value="high">High Sensitivity</option>
          </select>
        </label>
        <label for="bm-tco-scale">TCO Bunker Scale:
          <select id="bm-tco-scale">
            {scale_opts_tco}
          </select>
        </label>
        <label for="bm-tco-sites">Dispersed Builds:
          <input type="range" id="bm-tco-sites" min="1" max="10" step="1" value="3">
          <span id="bm-tco-sites-val" class="mono">3 site(s)</span>
        </label>
      </div>
      <div class="readout" id="bm-tco-readout" aria-live="polite"></div>
      <h3>Machine-Readable Civil, Bunker &amp; Underground Mining Material Price Register (USD_SYNTHETIC_UNQUOTED)</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Code</th><th scope="col">Material / System</th><th scope="col">Unit</th><th scope="col">Low</th><th scope="col">Mid</th><th scope="col">High</th><th scope="col">Basis / Benchmark</th></tr></thead>
          <tbody id="bm-mat-tbody"></tbody>
        </table>
      </div>
    </section>

    <section class="panel" id="tab-spoil" role="tabpanel" aria-labelledby="btn-spoil">
      <h2>4. Excavated Ground ("Spoil") Stratigraphy, Sellable % / Mass, Pricing &amp; Lawful Sale Channels</h2>
      <div class="controls">
        <label for="bm-spoil-scale">Cut Scale:
          <select id="bm-spoil-scale">
            {scale_opts_spoil}
          </select>
        </label>
        <label for="bm-spoil-strata">Soil / Bedrock Strata:
          <select id="bm-spoil-strata">
            {strata_opts_spoil}
          </select>
        </label>
        <label for="bm-spoil-haul">One-Way Haul Distance:
          <input type="range" id="bm-spoil-haul" min="0" max="100" step="5" value="25">
          <span id="bm-spoil-haul-val" class="mono">25 km</span>
        </label>
      </div>
      <div class="readout" id="bm-spoil-readout" aria-live="polite"></div>
      <p class="sub" id="bm-spoil-honest"></p>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Commodity Grade</th><th scope="col">Gross Mass</th><th scope="col">On-Site Reuse</th><th scope="col">Off-Site Sellable</th><th scope="col">% Total Mass</th><th scope="col">FOB Mid Price</th><th scope="col">Gross FOB Mid</th></tr></thead>
          <tbody id="bm-spoil-tbody"></tbody>
        </table>
      </div>
      <h3>DWG-BM-06: 0-100 km Haul-Distance Spoil NRV Curves &amp; Multi-Site Buy / Rent / DIY TCO</h3>
      <div class="svg-frame">{drawings["DWG-BM-06-spoil-nrv-and-tco-curves.svg"]}</div>
      <h3>Lawful Excavated Spoil Sale Channels &amp; Qualification Gates</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">ID</th><th scope="col">Sale Channel</th><th scope="col">Min Lot</th><th scope="col">Net Realiz.</th><th scope="col">Qualification Gates</th><th scope="col">Practical Scope</th></tr></thead>
          <tbody>{channels_rows}</tbody>
        </table>
      </div>
      <h3>Mineral-Rights, Clean-Fill, Quarry-Permit, SWPPP &amp; DOT Compliance Checklist</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Gate</th><th scope="col">Compliance Topic</th><th scope="col">Requirement</th><th scope="col">Status</th></tr></thead>
          <tbody>{spoil_gate_rows}</tbody>
        </table>
      </div>
    </section>

    <section class="panel" id="tab-logistics" role="tabpanel" aria-labelledby="btn-logistics">
      <h2>5. Dispersed Rural Multi-Site Logistics &amp; Honest Unincorporated Property-Tax Sensitivity</h2>
      <div class="banner">{legal_reality}</div>
      <div class="controls">
        <label for="bm-disp-sites">Dispersed Rural Sites:
          <input type="range" id="bm-disp-sites" min="1" max="10" step="1" value="3">
          <span id="bm-disp-sites-val" class="mono">3 sites</span>
        </label>
        <label for="bm-disp-km">Inter-Site Spacing:
          <input type="range" id="bm-disp-km" min="25" max="500" step="25" value="100">
          <span id="bm-disp-km-val" class="mono">100 km</span>
        </label>
        <label for="bm-tax-scale">Tax Sensitivity Scale:
          <select id="bm-tax-scale">
            {scale_opts_tax}
          </select>
        </label>
      </div>
      <div class="readout" id="bm-disp-readout" aria-live="polite"></div>
      <h3>Unincorporated County Millage Property-Tax Sensitivity (100% Assessment Proxy; Lawful Budget Planning Only)</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">County Millage Band</th><th scope="col">Effective Rate</th><th scope="col">Annual / Site</th><th scope="col">Annual (N Sites)</th><th scope="col">10-Yr (N Sites)</th><th scope="col">30-Yr (N Sites)</th></tr></thead>
          <tbody id="bm-tax-tbody"></tbody>
        </table>
      </div>
      <h3>Rural Axle, Road-Width &amp; Posted 20 t County Bridge Weight Screening</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Equipment ID</th><th scope="col">Machine Mass</th><th scope="col">Width</th><th scope="col">Gross Combo</th><th scope="col">20 t Bridge</th><th scope="col">Mitigation</th></tr></thead>
          <tbody>{bridge_rows}</tbody>
        </table>
      </div>
      <h3>Lawful Unincorporated County AHJ &amp; Permitting Checklist</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">ID</th><th scope="col">Authority</th><th scope="col">Lawful Verification Scope</th><th scope="col">Finding</th></tr></thead>
          <tbody>{ahj_rows}</tbody>
        </table>
      </div>
    </section>
  </main>

  <footer class="foot">
    SPDX-License-Identifier: Apache-2.0 / CC-BY-SA-4.0 | Open Construction Equipment (AI-assisted personal hobby/learning project) | Zero CDN, zero external URLs, zero host paths, zero physical validation or construction authorization.
  </footer>
</div>
<script id="bm-data" type="application/json">{data_json}</script>
<script>{_STUDIO_JS}</script>
</body>
</html>
"""
    if not html_doc.isascii():
        raise ConfigError("rendered bunker-mining studio HTML must remain pure ASCII")
    reject_private_location_data(html_doc, "bunkerMiningStudioHtml")
    return html_doc


__all__ = [
    "BUNKER_MINING_HTML_REL",
    "BUNKER_MINING_SCHEMA",
    "build_bunker_mining_bundle",
    "render_bunker_mining_studio_html",
    "serialize_bunker_mining_json",
]

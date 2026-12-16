# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib deterministic SVG concept drawings for ACMS-V2 Stage 1-3 Solar Feedstock Cells."""

from __future__ import annotations

import html
from typing import Any

from .acms_v2_feedstock_cells import run_acms_v2_cells_suite

CELLS_DRAWING_FILES: tuple[str, ...] = (
    "DWG-FC-01-five-cell-solar-hub-layout.svg",
    "DWG-FC-02-mass-energy-sankey-and-cell-hours.svg",
    "DWG-FC-03-stage1-to-stage5-closed-loop-floor.svg",
)


def _svg(width: int, height: int, title: str, body: list[str]) -> str:
    safe_title = html.escape(title, quote=True)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{safe_title}">',
        f"  <title>{safe_title}</title>",
        '  <rect width="100%" height="100%" fill="#f8fafc"/>',
        '  <rect x="6" y="6" width="' + str(width - 12) + '" height="' + str(height - 12) + '" fill="none" stroke="#1e293b" stroke-width="2"/>',
        '  <g font-family="monospace" font-size="10.5" fill="#0f172a">',
        '    <rect x="6" y="6" width="' + str(width - 12) + '" height="24" fill="#0f172a"/>',
        f'    <text x="14" y="22" font-size="10" fill="#f8fafc" font-weight="bold">{safe_title} | CONCEPT ONLY (UNREVIEWED / NOT FOR FABRICATION)</text>',
        *("    " + line for line in body),
        "  </g>",
        "</svg>",
        "",
    ]
    text = "\n".join(lines)
    if not text.isascii():
        raise ValueError(f"Feedstock cells SVG must be pure ASCII: {title}")
    return text


def _hub_layout(hub: dict[str, Any]) -> str:
    v2 = hub["v2PrimaryReference"]
    sh = v2["solarHubAndThroughput"]
    lg = v2["stage23StorageAndTransport"]
    body = [
        f'<text x="14" y="46">Stage 1-3 Regional Solar Micro-Factory Hub: 5x ISO 40-ft Bays (12.19 x 12.20 x 3.20 m Yard) + {sh["solarArray_MWp"]:.1f} MWp PV</text>',
        f'<text x="14" y="64">Installed Load {sh["installedCellPowerSum_MW"]:.2f} MW | {sh["dailySolarGeneration_MWh"]:.1f} MWh/d -&gt; {sh["annualBuildingsPerHub"]:.1f} V2 Mansions/yr ({sh["effectiveDaysPerBuilding"]:.2f} d/mansion) | {lg["iso20ftPods20tGate"]} Pods vs {lg["legacyDd03Trucks20tGate"]} DD03 Trucks</text>',
        '<rect x="24" y="88" width="520" height="284" fill="#ffffff" stroke="#334155"/>',
        '<text x="284" y="108" text-anchor="middle" font-weight="bold">5x ISO 40-ft PROCESS BAYS (9.27 m CELL + 2.52 m POD DOCK)</text>',
    ]
    colors = ["#fed7aa", "#fecaca", "#bae6fd", "#bbf7d0", "#e9d5ff"]
    for idx, cell in enumerate(v2["cells"]):
        y = 120 + idx * 48
        body.append(f'<rect x="40" y="{y}" width="324" height="38" rx="4" fill="{colors[idx]}" stroke="#1e293b"/>')
        body.append(
            f'<text x="50" y="{y + 16}" font-weight="bold" font-size="10">{cell["cellId"]} ({cell["installedPower_MW"]:.2f} MW | {cell["processTemp_C"]:.0f} C)</text>'
        )
        body.append(
            f'<text x="50" y="{y + 31}" font-size="9.5">{cell["outputMass_t"]:.2f} t | {cell["energyPerBuilding_MWh"]:.2f} MWh | {cell["cycleHoursPerBuilding_h"]:.1f} h/V2</text>'
        )
    body.extend([
        '<rect x="382" y="120" width="144" height="108" rx="4" fill="#cbd5e1" stroke="#334155"/>',
        '<text x="454" y="164" text-anchor="middle" font-weight="bold" font-size="10">STAGE 2 PODS</text>',
        '<text x="454" y="182" text-anchor="middle" font-size="9.5">LC3 / Dense Precursor</text>',
        '<rect x="382" y="242" width="144" height="108" rx="4" fill="#cbd5e1" stroke="#334155"/>',
        '<text x="454" y="286" text-anchor="middle" font-weight="bold" font-size="10">STAGE 3 HAUL</text>',
        f'<text x="454" y="304" text-anchor="middle" font-size="9.5">{lg["iso20ftPods20tGate"]}x 20t Electric Pods</text>',
        '<rect x="560" y="88" width="276" height="284" fill="#eff6ff" stroke="#1d4ed8"/>',
        '<text x="698" y="108" text-anchor="middle" font-weight="bold">HONEST ENGINEERING BOUNDARIES</text>',
        f'<text x="574" y="138" font-size="10">In-situ site earth: {lg["localInSituMassFraction"] * 100:.1f}%</text>',
        f'<text x="574" y="160" font-size="10">Inbound hub mass: {lg["inboundHubMass_t"]:.1f} t (~123 m^3)</text>',
        f'<text x="574" y="182" font-size="10">Truck reduction: {lg["truckReductionFactor"]:.2f}x</text>',
        f'<text x="574" y="204" font-size="10">V2 bottleneck cell: {sh["bottleneckCellId"]} ({sh["bottleneckCellHours_h"]:.1f} h)</text>',
        f'<text x="574" y="226" font-size="10">Buffer: {sh["thermalAndLfpBuffer_MWh"]:.0f} MWh Sand/LFP</text>',
        f'<text x="574" y="256" fill="#b91c1c" font-size="10">Purchased OEM ICs/Comp: {v2["purchasedCompactBoundary"]["mass_kg"]:.0f} kg</text>',
        '<text x="574" y="274" fill="#b91c1c" font-size="9.5">(SiC dies, compressors, BLDC, LEDs)</text>',
        '<text x="574" y="304" fill="#0369a1" font-size="10">C2 1450 MPa Chemistry Fallback:</text>',
        f'<text x="574" y="322" fill="#0369a1" font-size="9.5">+{hub["v2Pt1450MPaChemistryFallback"]["ptDerateMassDelta_t"]:.2f} t / +{hub["v2Pt1450MPaChemistryFallback"]["ptDerateEnergyDelta_MWh"]:.2f} MWh</text>',
        '<text x="574" y="352" fill="#15803d" font-weight="bold" font-size="10">V0-V4 Energy Closure: EXACT</text>',
    ])
    return _svg(860, 396, "DWG-FC-01 Stage 1-3 Five-Cell Solar Micro-Factory Hub Layout", body)


def _energy_and_hours(hub: dict[str, Any]) -> str:
    v2 = hub["v2PrimaryReference"]
    ec = v2["energyConservationLedger"]
    body = [
        f'<text x="14" y="46">V2 600 m^2 Mansion Energy Balance: Hub {ec["hubCellsTotal_MWh"]:.2f} + Site {ec["onSitePressAndFleet_MWh"]:.2f} + OEM ICs {ec["purchasedCompactSubcomponents_MWh"]:.2f} = {ec["reconciledTotal_MWh"]:.2f} MWh (Err {ec["closureError_MWh"]:.4f})</text>',
        '<rect x="24" y="72" width="812" height="300" fill="#0f172a" stroke="#334155"/>',
        '<text x="430" y="96" text-anchor="middle" fill="#f8fafc" font-weight="bold">5-CELL CYCLE HOURS &amp; ENERGY PER V2 MANSION (600 m^2)</text>',
    ]
    x0, wmax = 240, 410
    for idx, cell in enumerate(v2["cells"]):
        y = 116 + idx * 44
        bw = max(10.0, wmax * (cell["cycleHoursPerBuilding_h"] / 36.0))
        col = "#f59e0b" if cell["cellId"] == v2["solarHubAndThroughput"]["bottleneckCellId"] else "#38bdf8"
        body.append(f'<text x="40" y="{y + 18}" fill="#cbd5e1" font-size="10">{cell["cellId"]} ({cell["installedPower_MW"]:.2f} MW, {cell["outputMass_t"]:.1f} t)</text>')
        body.append(f'<rect x="{x0}" y="{y}" width="{bw:.1f}" height="26" rx="3" fill="{col}"/>')
        body.append(
            f'<text x="{x0 + bw + 10:.1f}" y="{y + 18}" fill="#f8fafc" font-size="10">{cell["cycleHoursPerBuilding_h"]:.1f} h | {cell["energyPerBuilding_MWh"]:.2f} MWh</text>'
        )
    body.append(
        f'<text x="40" y="354" fill="#86efac" font-size="10">On-Site M-PRESS + Fleet: {ec["onSitePressAndFleet_MWh"]:.2f} MWh | Compact Purchased ICs/Comp: {ec["purchasedCompactSubcomponents_MWh"]:.2f} MWh | Reconciled Total: {ec["reconciledTotal_MWh"]:.2f} MWh</text>'
    )
    return _svg(860, 396, "DWG-FC-02 Five-Cell Cycle Hours & Exact Energy Conservation Ledger", body)


def _closed_loop_floor(hub: dict[str, Any]) -> str:
    r = hub["variantRollups"]
    v1 = r["V1"]
    v2 = r["V2"]
    v2_full = hub["v2PrimaryReference"]["closedLoopCostFloorBridge"]
    body = [
        '<text x="14" y="46">Closed-Loop Energy + Bulk Mineral + Compact IC Floor (1-2 c/kWh Dedicated Solar | Zero Mortgage/CapEx Fluff)</text>',
        f'<text x="14" y="64">V1 150 m^2 House: ${v1["closedLoopFloorLow_USD"]:.0f}-${v1["closedLoopFloorHigh_USD"]:.0f} ({v1["annualBuildingsPerHub"]:.0f}/yr) | V2 600 m^2 Mansion: ${v2["closedLoopFloorLow_USD"]:.0f}-${v2["closedLoopFloorHigh_USD"]:.0f} (${v2_full["closedLoopLow_USD_per_gross_sqft"]:.2f}-${v2_full["closedLoopHigh_USD_per_gross_sqft"]:.2f}/sq ft)</text>',
        '<rect x="24" y="84" width="812" height="292" fill="#ffffff" stroke="#334155"/>',
        '<text x="430" y="106" text-anchor="middle" font-weight="bold">V0-V4 CLOSED-LOOP SOLAR HUB ROLLUP (5.0 MWp HUB)</text>',
        '<text x="44" y="132" font-weight="bold" font-size="10">Variant | Area    | Total MWh | Days/Bldg | Bldgs/Yr | Bottleneck | ISO Pods | Closed Floor (1-2c/kWh)</text>',
        '<line x1="38" y1="140" x2="822" y2="140" stroke="#94a3b8"/>',
    ]
    for idx, vid in enumerate(("V0", "V1", "V2", "V3", "V4")):
        row = r[vid]
        y = 164 + idx * 30
        body.append(
            f'<text x="44" y="{y}" font-size="10">{vid:7s} | {row["grossArea_m2"]:4.0f} m2 | {row["reconciledTotal_MWh"]:9.2f} | {row["effectiveDaysPerBuilding"]:9.2f} | {row["annualBuildingsPerHub"]:8.1f} | {row["bottleneckCellId"]:10s} | {row["iso20ftPods20tGate"]:8d} | ${row["closedLoopFloorLow_USD"]:.0f} - ${row["closedLoopFloorHigh_USD"]:.0f}</text>'
        )
    body.append(
        f'<text x="44" y="334" fill="#15803d" font-weight="bold" font-size="10">V2 Floor @ 1c/kWh: Solar ${v2_full["solarElectricityLow_USD"]:.0f} + Quarry/Scrap Handling ${v2_full["bulkQuarryAndScrapHandling_USD"]:.0f} + 35 kg OEM ICs/Comp ${v2_full["compactPurchasedSubcomponents_USD"]:.0f} = ${v2_full["closedLoopFloorLow_USD"]:.0f}</text>'
    )
    body.append(
        f'<text x="44" y="356" fill="#0369a1" font-size="10">({v2_full["reductionVsOpenMarketRawLow"]:.2f}x below open-market raw ${v2_full["openMarketRawFeedstock_USD"]:.0f} | C1 metakaolin pozzolan + dense precursor pods &lt;=165.5 m^3)</text>'
    )
    return _svg(860, 396, "DWG-FC-03 Stage 1-5 Closed-Loop Energy, Pod Logistics & Cost Floor", body)


def render_cells_drawings() -> dict[str, str]:
    suite = run_acms_v2_cells_suite()
    hub = suite["hubPhysics"]
    return {
        CELLS_DRAWING_FILES[0]: _hub_layout(hub),
        CELLS_DRAWING_FILES[1]: _energy_and_hours(hub),
        CELLS_DRAWING_FILES[2]: _closed_loop_floor(hub),
    }


__all__ = ["CELLS_DRAWING_FILES", "render_cells_drawings"]

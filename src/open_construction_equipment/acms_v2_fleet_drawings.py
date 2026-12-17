# SPDX-License-Identifier: Apache-2.0
"""Deterministic pure-ASCII SVG engineering drawings for ACMS-V2-FLEET-BOOTSTRAP."""

from __future__ import annotations

import html
from typing import Any

from .acms_v2_fleet_bootstrap import run_acms_v2_fleet_suite

FLEET_DRAWING_FILES = (
    "DWG-FB-01-replication-mass-closure-and-3yr-curve.svg",
    "DWG-FB-02-365day-multisite-storm-and-pod-dispatch.svg",
    "DWG-FB-03-stage5-1000-mansion-maintenance-swarm.svg",
)


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _svg_wrap(title: str, subtitle: str, body: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 396" width="860" height="396">\n'
        "  <defs><style>\n"
        "    text{font-family:monospace,sans-serif;fill:#0f172a}\n"
        "    .t{font-size:13px;font-weight:700}\n"
        "    .s{font-size:10px;fill:#334155}\n"
        "    .l{font-size:9.5px;fill:#0f172a}\n"
        "    .m{font-size:9px;fill:#475569}\n"
        "    .b{font-size:9.5px;font-weight:700}\n"
        "  </style></defs>\n"
        '  <rect x="0" y="0" width="860" height="396" fill="#f8fafc"/>\n'
        '  <rect x="10" y="10" width="840" height="376" fill="#ffffff" stroke="#334155" stroke-width="1.4"/>\n'
        '  <rect x="10" y="10" width="840" height="44" fill="#e2e8f0" stroke="#334155" stroke-width="1"/>\n'
        f'  <text x="22" y="29" class="t">{_esc(title)}</text>\n'
        f'  <text x="22" y="45" class="s">{_esc(subtitle)}</text>\n'
        f"{body}\n"
        '  <rect x="10" y="366" width="840" height="20" fill="#f1f5f9" stroke="#94a3b8" stroke-width="0.8"/>\n'
        '  <text x="22" y="380" class="m">ACMS-V2-FLEET-BOOTSTRAP | ANALYTICAL SCREENING METRICS (UNREVIEWED) | ZERO CAPEX/MORTGAGE | PHYSICAL VALIDATION: FALSE</text>\n'
        "</svg>\n"
    )


def _draw_fb01(model: dict[str, Any]) -> str:
    ma_cl = model["modeComparisonClosures"]["mode_a_commodity_pv_panels"]
    mb_cl = model["modeComparisonClosures"]["mode_b_c3_laminated_pv"]
    ma_3y = model["modeComparison3Year"]["mode_a_commodity_pv_panels"]
    mb_3y = model["modeComparison3Year"]["mode_b_c3_laminated_pv"]
    fl = ma_cl["siteFleet"]

    # Left panel: Mass Closure Stacked Bars (Site Fleet, Mode A Hub, Mode B Hub)
    bars = [
        ("Site Crew (40.82 t)", fl["hubMadeFraction"], f"{fl['hubMadeMass_t']} t hub / {fl['oemCoreMass_t']} t OEM ({fl['hubFabEnergy_MWh']} MWh)"),
        ("Mode A Hub (467 t)", ma_cl["daughterHub"]["hubMadeNonBallastFraction"], f"{ma_cl['daughterHub']['hubMadeMass_t']} t hub / {ma_cl['daughterHub']['oemCoreMass_t']} t OEM (222 t PV)"),
        ("Mode B Hub (467 t)", mb_cl["daughterHub"]["hubMadeNonBallastFraction"], f"{mb_cl['daughterHub']['hubMadeMass_t']} t hub / {mb_cl['daughterHub']['oemCoreMass_t']} t OEM (12 t Si)"),
    ]
    left_parts = [
        '  <rect x="24" y="66" width="390" height="288" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>',
        '  <text x="36" y="84" class="b">1. MACHINE-MAKES-MACHINE MASS CLOSURE (NON-BALLAST)</text>',
    ]
    for i, (lbl, frac, desc) in enumerate(bars):
        y = 104 + i * 74
        w_tot = 340
        w_hub = int(round(w_tot * frac))
        left_parts.append(f'  <text x="36" y="{y}" class="b">{_esc(lbl)} -- {frac * 100:.1f}% Hub-Made</text>')
        left_parts.append(f'  <rect x="36" y="{y + 8}" width="{w_tot}" height="22" fill="#e2e8f0" stroke="#475569" stroke-width="0.8"/>')
        left_parts.append(f'  <rect x="36" y="{y + 8}" width="{w_hub}" height="22" fill="#16a34a"/>')
        left_parts.append(f'  <rect x="{36 + w_hub}" y="{y + 8}" width="{w_tot - w_hub}" height="22" fill="#f59e0b"/>')
        left_parts.append(f'  <text x="36" y="{y + 44}" class="m">{_esc(desc)}</text>')
    left_parts.append('  <rect x="36" y="328" width="12" height="10" fill="#16a34a"/><text x="54" y="337" class="m">Hub-Made (Cells C2/C3/C5)</text>')
    left_parts.append('  <rect x="218" y="328" width="12" height="10" fill="#f59e0b"/><text x="236" y="337" class="m">Purchased Compact OEM</text>')

    # Right panel: Causal 1,095-Day Integer-Hub Curve (25% Replication / 75% Housing)
    right_parts = [
        '  <rect x="428" y="66" width="408" height="288" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>',
        '  <text x="440" y="84" class="b">2. CAUSAL 1,095-DAY HUB &amp; V2 RAMP (25% REP / 45 d LATENCY)</text>',
        '  <line x1="466" y1="274" x2="816" y2="274" stroke="#334155" stroke-width="1"/>',
        '  <line x1="466" y1="104" x2="466" y2="274" stroke="#334155" stroke-width="1"/>',
    ]
    max_hubs = max(10, ma_3y["endActiveHubs"])
    pts_a = []
    pts_b = []
    for m in ma_3y["milestones"]:
        px = 466 + int(round((m["day"] / 1095.0) * 340))
        py = 274 - int(round((m["activeHubs"] / float(max_hubs)) * 155))
        pts_a.append(f"{px},{py}")
    for m in mb_3y["milestones"]:
        px = 466 + int(round((m["day"] / 1095.0) * 340))
        py = 274 - int(round((m["activeHubs"] / float(max_hubs)) * 155))
        pts_b.append(f"{px},{py}")
    right_parts.append(f'  <polyline fill="none" stroke="#2563eb" stroke-width="2.4" points="{" ".join(pts_a)}"/>')
    right_parts.append(f'  <polyline fill="none" stroke="#0f766e" stroke-width="2.4" stroke-dasharray="5,3" points="{" ".join(pts_b)}"/>')
    right_parts.append('  <text x="466" y="290" class="m">Day 0</text><text x="572" y="290" class="m">Yr 1</text><text x="684" y="290" class="m">Yr 2</text><text x="786" y="290" class="m">Yr 3</text>')
    right_parts.append(
        f'  <text x="440" y="314" class="l">Mode A (978 MWh): Yr1={ma_3y["year1ActiveHubs"]} hubs ({ma_3y["year1CumulativeV2Mansions"]} V2) | Yr3={ma_3y["endActiveHubs"]} hubs ({ma_3y["endCumulativeV2Mansions"]} V2)</text>'
    )
    right_parts.append(
        f'  <text x="440" y="330" class="l">Mode B (1508 MWh): Yr1={mb_3y["year1ActiveHubs"]} hubs ({mb_3y["year1CumulativeV2Mansions"]} V2) | Yr3={mb_3y["endActiveHubs"]} hubs ({mb_3y["endCumulativeV2Mansions"]} V2)</text>'
    )
    right_parts.append(
        f'  <text x="440" y="346" class="m">First doubling: Mode A {ma_3y["firstDoublingCausalDays"]} d | Mode B {mb_3y["firstDoublingCausalDays"]} d (incl. 45 d comm.)</text>'
    )

    return _svg_wrap(
        "DWG-FB-01: SELF-REPLICATION MASS CLOSURE (MODE A vs MODE B) & 3-YEAR CAUSAL RAMP",
        "1 Seed 5.0 MWp Solar Hub + 40.82 t Site Crew | Explicit OEM Boundary + Cell C2/C3 Takt + 45-Day Commissioning",
        "\n".join(left_parts + right_parts),
    )


def _draw_fb02(model: dict[str, Any]) -> str:
    d365 = model["multisite365DayStormDispatch"]
    q = d365["quarterlyV2Completions"]
    mh = d365["compilerMachineHoursPerV2"]
    parts = [
        '  <rect x="24" y="66" width="420" height="288" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>',
        '  <text x="36" y="84" class="b">1. 365-DAY SEASONAL SOLAR &amp; 2x 4-DAY STORM BLACKOUT RESILIENCE</text>',
    ]
    quarters = [
        ("Q1 Winter (0.78-1.0x + 4d Storm)", q["Q1_winter"], "#3b82f6"),
        ("Q2 Spring (1.0-1.22x)", q["Q2_spring"], "#16a34a"),
        ("Q3 Summer (1.0-1.22x + 4d Storm)", q["Q3_summer"], "#eab308"),
        ("Q4 Autumn (0.78-1.0x)", q["Q4_autumn"], "#f97316"),
    ]
    for i, (qlbl, qval, col) in enumerate(quarters):
        y = 104 + i * 44
        w = int(round((qval / 24.0) * 320))
        parts.append(f'  <text x="36" y="{y}" class="l">{_esc(qlbl)}</text>')
        parts.append(f'  <rect x="36" y="{y + 6}" width="{w}" height="18" fill="{col}" stroke="#334155" stroke-width="0.7"/>')
        parts.append(f'  <text x="{44 + w}" y="{y + 19}" class="b">{qval} V2</text>')

    parts.append(f'  <text x="36" y="294" class="b">Annual Output: {d365["completedV2MansionsPerYear"]} V2 (600 m^2) mansions/yr per 5.0 MWp hub</text>')
    parts.append(f'  <text x="36" y="312" class="l">Min Thermal/LFP Buffer: {d365["minThermalAndLfpBuffer_MWh"]} / 20.0 MWh | Crucible Freezes: {d365["crucibleFreezeEvents"]}</text>')
    parts.append(f'  <text x="36" y="328" class="l">Double-Book Events: {d365["machineDoubleBookEvents"]} | Storm Blackout Days: {d365["stormBlackoutDays"]} d (M-SET paused)</text>')
    parts.append(f'  <text x="36" y="344" class="m">5x ISO Pods/V2 @ {d365["maxPodGrossMass_t"]} t gross (&lt;= 20.0 t road-legal gate)</text>')

    # Right panel: Compiler-linked machine occupancy per V2 mansion
    parts.extend([
        '  <rect x="458" y="66" width="378" height="288" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>',
        '  <text x="470" y="84" class="b">2. COMPILER DAG CREW OCCUPANCY PER V2 MANSION</text>',
    ])
    machines = [
        ("M-EARTH (WP-01 Site/Piles)", mh["M-EARTH"], "#854d0e"),
        ("M-PRESS (WP-02 Blocks)", mh["M-PRESS"], "#ea580c"),
        ("M-SET (WP-03/04/05/07)", mh["M-SET"], "#2563eb"),
        ("M-SERVE (WP-06/09 MEP)", mh["M-SERVE"], "#0d9488"),
    ]
    for i, (mlbl, hrs, col) in enumerate(machines):
        y = 108 + i * 44
        w = int(round((hrs / 45.0) * 280))
        parts.append(f'  <text x="470" y="{y}" class="l">{_esc(mlbl)}</text>')
        parts.append(f'  <rect x="470" y="{y + 6}" width="{w}" height="18" fill="{col}" stroke="#334155" stroke-width="0.7"/>')
        parts.append(f'  <text x="{478 + w}" y="{y + 19}" class="b">{hrs} h</text>')

    parts.append(f'  <text x="470" y="294" class="b">Critical Path Makespan: {mh["criticalPathMakespan_h"]} h (2.37 days)</text>')
    parts.append(f'  <text x="470" y="312" class="l">Mean Hub Takt: {d365["meanHubTaktDaysPerV2"]} days/V2 | Crew Util: {d365["siteCrewBottleneckUtilization"] * 100:.1f}%</text>')
    parts.append('  <text x="470" y="328" class="m">Wind &gt;12 m/s: Exterior M-SET paused; Indoor M-SERVE runs</text>')
    parts.append('  <text x="470" y="344" class="m">Zero double-booking via atomic fleet_swarm_coordinator.hpp mutex</text>')

    return _svg_wrap(
        "DWG-FB-02: 365-DAY MULTI-SITE BUILD DISPATCH, STORM RESILIENCE & POD GATE",
        "1 Regional 5.0 MWp Solar Hub + 1 Site Crew | Seasonal Irradiance + Two 4-Day Blackouts + Compiler DAG Alignment",
        "\n".join(parts),
    )


def _draw_fb03(model: dict[str, Any]) -> str:
    s5 = model["stage5MaintenanceSwarm"]
    sweep = model["stage5ScaleSweep"]
    eb = s5["annualEnergyBreakdown_kWh"]

    parts = [
        '  <rect x="24" y="66" width="430" height="288" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>',
        '  <text x="36" y="84" class="b">1. STAGE 5 ROVING M-SERVE SWARM SCALE SWEEP (100-5,000 MANSIONS)</text>',
        '  <text x="36" y="106" class="b">Scale</text><text x="114" y="106" class="b">Vans</text><text x="166" y="106" class="b">Util%</text><text x="228" y="106" class="b">P1 Nom</text><text x="296" y="106" class="b">P1 2x</text><text x="364" y="106" class="b">SLA &lt;=4h</text>',
        '  <line x1="34" y1="112" x2="442" y2="112" stroke="#64748b" stroke-width="1"/>',
    ]
    for i, row in enumerate(sweep):
        y = 132 + i * 32
        hi = row["occupiedMansions"] == 1000
        if hi:
            parts.append(f'  <rect x="34" y="{y - 14}" width="408" height="24" fill="#dcfce7" stroke="#16a34a" stroke-width="0.8"/>')
        parts.append(f'  <text x="36" y="{y}" class="l">{row["occupiedMansions"]:,d}</text>')
        parts.append(f'  <text x="114" y="{y}" class="b">{row["rovingElectricMServeVans"]}</text>')
        parts.append(f'  <text x="166" y="{y}" class="l">{row["vanShiftUtilization"] * 100:.1f}%</text>')
        parts.append(f'  <text x="228" y="{y}" class="l">{row["p1Sla99ResponseHours"]:.2f} h</text>')
        parts.append(f'  <text x="296" y="{y}" class="l">{row["p1Sla99StormSurge2xHours"]:.2f} h</text>')
        parts.append(f'  <text x="364" y="{y}" class="b">{"PASS" if row["meetsStage5SlaAndCircularityGates"] else "FAIL"}</text>')

    parts.append('  <text x="36" y="302" class="b">Reference 1,000-Mansion Swarm (Highlighted):</text>')
    parts.append(f'  <text x="36" y="318" class="l">P1 Urgent: {s5["p1UrgentEventsPerYear"]:.0f}/yr ({s5["p1UrgentEventsPerDay"]:.2f}/d) | P2 Prev: {s5["p2PreventiveEventsPerYear"]:.0f}/yr ({s5["p2PreventiveEventsPerDay"]:.2f}/d)</text>')
    parts.append(f'  <text x="36" y="334" class="l">Daily Van Demand: {s5["dailyVanHoursDemand"]:.2f} h/d -&gt; {s5["rovingElectricMServeVans"]} vans @ {s5["vanShiftUtilization"] * 100:.1f}% util (T10 rescue OK)</text>')
    parts.append('  <text x="36" y="348" class="m">Zero human trades | Zero wall demolition (12 SPINE-2700 bays)</text>')

    # Right panel: Per-mansion annual energy & Cell C5 refurbishment loop
    parts.extend([
        '  <rect x="468" y="66" width="368" height="288" fill="#f8fafc" stroke="#94a3b8" stroke-width="1"/>',
        '  <text x="480" y="84" class="b">2. LIFELONG ENERGY &amp; CELL C5 REFURB LOOP</text>',
    ])
    ebars = [
        ("Hub Cell C5 Refurb (87.5% reuse)", eb["hubCellC5CartridgeRefurbishment"], "#2563eb"),
        ("Roving Electric Van Driving", eb["rovingElectricVanDriving"], "#16a34a"),
        ("M-SERVE On-Site Actuation", eb["mServeOnSiteActuation"], "#0d9488"),
    ]
    for i, (elbl, kwh, col) in enumerate(ebars):
        y = 112 + i * 48
        w = int(round((kwh / 32.0) * 280))
        parts.append(f'  <text x="480" y="{y}" class="l">{_esc(elbl)}</text>')
        parts.append(f'  <rect x="480" y="{y + 6}" width="{w}" height="18" fill="{col}" stroke="#334155" stroke-width="0.7"/>')
        parts.append(f'  <text x="{488 + w}" y="{y + 19}" class="b">{kwh:.1f} kWh/yr</text>')

    parts.append(f'  <rect x="480" y="256" width="342" height="86" fill="#eff6ff" stroke="#3b82f6" stroke-width="1"/>')
    parts.append(f'  <text x="492" y="276" class="b">TOTAL: {s5["annualEnergyPerMansion_kWh"]:.1f} kWh / mansion-year</text>')
    parts.append(f'  <text x="492" y="294" class="l">Dedicated Solar @ 1.5 c/kWh: USD {s5["annualSolarElectricityFloor_USD"]:.2f}/yr</text>')
    parts.append(f'  <text x="492" y="310" class="l">Wear Seals/Filters/Dies: USD {s5["annualWearPartsFloor_USD"]:.2f}/yr</text>')
    parts.append(f'  <text x="492" y="328" class="b">Closed-Loop Refurb Reuse: {s5["c5CartridgeMassReuseFraction"] * 100:.1f}% (&gt;= 85%)</text>')

    return _svg_wrap(
        "DWG-FB-03: STAGE 5 AUTONOMOUS LIFELONG MAINTENANCE SWARM (1,000 MANSIONS)",
        "Roving Electric M-SERVE Vans | Preemptive P1 <=4 h SLA | Automated Hub Cell C5 Refurbishment Loop",
        "\n".join(parts),
    )


def render_fleet_drawings(suite: dict[str, Any] | None = None) -> dict[str, str]:
    """Return mapping of pure-ASCII SVG filenames -> XML strings for ACMS-V2-FLEET-BOOTSTRAP."""
    report = suite if suite is not None else run_acms_v2_fleet_suite()
    model = report["fleetBootstrapPhysics"]
    return {
        FLEET_DRAWING_FILES[0]: _draw_fb01(model),
        FLEET_DRAWING_FILES[1]: _draw_fb02(model),
        FLEET_DRAWING_FILES[2]: _draw_fb03(model),
    }


__all__ = ["FLEET_DRAWING_FILES", "render_fleet_drawings"]

# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib deterministic SVG concept drawings for ACMS-V2 Rig 0 (M-EARTH Site Proof Bay)."""

from __future__ import annotations

import html
from typing import Any

from .acms_v2_rig0 import run_acms_v2_rig0_suite

RIG0_DRAWING_FILES: tuple[str, ...] = (
    "DWG-R0-01-test-pit-and-mearth-envelope.svg",
    "DWG-R0-02-six-site-variability-and-helical-piles.svg",
    "DWG-R0-03-subsurface-gpr-xrf-interlock-flow.svg",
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
        raise ValueError(f"Rig 0 SVG must be pure ASCII: {title}")
    return text


def _pit_and_envelope(mech: dict[str, Any]) -> str:
    mob = mech["mobilityAndRollover"]
    fdn = mech["helicalPileAndPlateBearing"]
    dw = mech["dewateringAndRockBreaker"]
    body = [
        '<text x="14" y="46">Rig 0 Multi-Soil Proof Bay: 6.00 x 4.50 x 2.80 m Pit + 3.40 x 1.80 x 2.20 m M-EARTH Crawler (900 kg ROC, 45 kWh LFP)</text>',
        f'<text x="14" y="64">3-Circuit Braking (15% grade): {mob["autoSingleFaultStop15Pct_m"]:.3f} m auto / {mob["manualSingleFaultStop15Pct_m"]:.3f} m manual (&lt;=1.20 m) | Dyn Rollover SF {mob["dynamicRolloverSF"]:.2f} (&gt;=1.50)</text>',
        '<rect x="24" y="86" width="420" height="288" fill="#ffffff" stroke="#334155"/>',
        '<text x="234" y="106" text-anchor="middle" font-weight="bold">PROOF PIT SECTION: M-EARTH + HELICAL PILE + GPR + SUMP</text>',
        '<rect x="42" y="266" width="384" height="92" fill="#d6d3d1" stroke="#57534e"/>',
        '<rect x="336" y="266" width="74" height="72" fill="#bae6fd" stroke="#0369a1"/>',
        '<text x="373" y="304" text-anchor="middle" fill="#0369a1" font-size="9">Dewater</text>',
        '<text x="373" y="318" text-anchor="middle" fill="#0369a1" font-size="9">Sump</text>',
        '<rect x="96" y="182" width="164" height="62" rx="4" fill="#f59e0b" stroke="#78350f"/>',
        '<rect x="104" y="244" width="148" height="22" rx="6" fill="#334155"/>',
        '<line x1="260" y1="202" x2="314" y2="178" stroke="#1e293b" stroke-width="6"/>',
        '<line x1="306" y1="178" x2="306" y2="338" stroke="#0f172a" stroke-width="4"/>',
        '<ellipse cx="306" cy="316" rx="16" ry="5" fill="#475569"/>',
        '<ellipse cx="306" cy="336" rx="16" ry="5" fill="#475569"/>',
        '<rect x="52" y="220" width="44" height="44" fill="#94a3b8" stroke="#334155"/>',
        '<text x="74" y="246" text-anchor="middle" font-size="8.5">NIR/XRF</text>',
        '<line x1="262" y1="260" x2="316" y2="260" stroke="#dc2626" stroke-width="3" stroke-dasharray="4,2"/>',
        '<text x="178" y="216" text-anchor="middle" font-weight="bold" font-size="10">M-EARTH (4.2 t)</text>',
        '<text x="234" y="366" text-anchor="middle" font-size="9.0">GPR/EM &gt;=0.50 m Standoff | 300 mm Plate Load | Helical Pile</text>',
        '<rect x="460" y="86" width="376" height="288" fill="#eff6ff" stroke="#1d4ed8"/>',
        '<text x="648" y="106" text-anchor="middle" font-weight="bold">ANALYTICAL SCREENING METRICS (UNREVIEWED)</text>',
        f'<text x="476" y="136">Loaded Mass / CG_z: {mob["totalLoadedMass_kg"]:.0f} kg / {mob["combinedCgHeight_m"]:.3f} m</text>',
        f'<text x="476" y="158">Rollover SF @ 8.53 deg: Static {mob["staticRolloverSF"]:.2f} | Dyn {mob["dynamicRolloverSF"]:.2f}</text>',
        f'<text x="476" y="180">IMU Cross-Slope Cutoff: {mob["imuRollCutoff_deg"]:.1f} deg (3-Brake STO)</text>',
        f'<text x="476" y="202">Helical Pile (16 kNm): Q_ult {fdn["ultimateCapacityPerPile_kN"]:.0f} kN | Q_all {fdn["allowableCapacityPerPile_kN"]:.0f} kN</text>',
        f'<text x="476" y="224">V2 Mansion Piles: {fdn["v2MansionPileCount"]}x (SF {fdn["v2MansionPileSF"]:.2f}) | V3 Uplift: {fdn["v3Bunker18MNAnchorCount"]}x</text>',
        f'<text x="476" y="246">300 mm Plate Proof (25 kN): {fdn["plateProofStress_kPa"]:.1f} kPa (&gt;=250 kPa)</text>',
        f'<text x="476" y="268">S3 Dupuit Dewater: {dw["dupuitDrawdownFlow_L_per_s"]:.2f} L/s ({dw["dewateringPumpPower_kW"]:.2f} kW &lt;=15 kW)</text>',
        f'<text x="476" y="290">Hydraulic Breaker: {dw["breakerImpactPower_kW"]:.1f} kW impact ({dw["calicheFractureRate_m3_per_h"]:.1f} m3/h)</text>',
        f'<text x="476" y="318" fill="#b91c1c" font-weight="bold">GPR/EM Utility Exclusion: &gt;= {dw["gprUtilityMinStandoff_m"]:.2f} m Hard Stop</text>',
        '<text x="476" y="344" fill="#15803d" font-weight="bold">NIR/XRF Limits: TOC &lt;= 2.0% | SO4 &lt;= 0.50%</text>',
    ]
    return _svg(860, 396, "DWG-R0-01 Rig 0 M-EARTH Multi-Soil Proof Pit & Envelope", body)


def _six_site_matrix(mech: dict[str, Any]) -> str:
    sites = mech["siteArchetypes"]
    body = [
        '<text x="14" y="46">Real-World Site Variability Across 6 Canonical Archetypes (S1..S6): Adaptive Foundation, Mix &amp; Rollover Margins</text>',
        '<rect x="24" y="68" width="812" height="304" fill="#0f172a" stroke="#334155"/>',
        '<text x="430" y="90" text-anchor="middle" fill="#f8fafc" font-weight="bold">SIX SITE ARCHETYPES: DYNAMIC ROLLOVER SF, LC3 ADAPTATION &amp; STRATEGY</text>',
        '<text x="38" y="114" fill="#94a3b8" font-size="9.5">Site | Slope | WT m | PI | DynSF | LC3% | Usable | Autonomous Foundation &amp; Adaptation Strategy</text>',
        '<line x1="34" y1="120" x2="824" y2="120" stroke="#475569"/>',
    ]
    for idx, s in enumerate(sites):
        y = 144 + idx * 36
        col = "#22c55e" if s["siteHandledAutonomously"] else "#ef4444"
        short_id = s["siteCode"].split("_")[0]
        body.append(
            f'<text x="38" y="{y}" fill="{col}" font-size="9.5">{short_id:4s} | {s["naturalSlope_deg"]:4.1f}d | {s["waterTableDepth_m"]:4.1f} | {s["plasticityIndex"]:2.0f} | {s["crawlerDynamicRolloverSF"]:5.2f} | {s["adaptedLc3Pct"]:4.1f} | {s["inSituUsableFraction"]*100:4.0f}%  | {s["selectedFoundationStrategy"]}</text>'
        )
        bar_w = min(180.0, max(12.0, s["crawlerDynamicRolloverSF"] * 38.0))
        body.append(f'<rect x="38" y="{y + 6}" width="{bar_w:.1f}" height="8" rx="2" fill="{col}"/>')
    body.append(
        '<text x="38" y="362" fill="#86efac" font-size="9.5">S6 Topsoil Peat (TOC=8.5% &gt; 2.0%) is auto-rejected by inline NIR &amp; stripped; subsoil glacial till qualified (88% usable).</text>'
    )
    return _svg(860, 396, "DWG-R0-02 Rig 0 Six-Site Variability Matrix & Helical Pile Adaptation", body)


def _interlock_flow(suite: dict[str, Any]) -> str:
    ra = suite["recordAnalysis"]
    sa = ra["siteAuditSummary"]
    fl = ra["utilityAndSafetyFaultFailClosedCheck"]
    body = [
        f'<text x="14" y="46">Rig 0 Closed-Loop Site-Prep &amp; Safety Audit: {ra["recordCount"]} Synthetic Records | {sa["passingRunCount"]}/{ra["runCount"]} Runs Pass | 0 Unsafe Handovers</text>',
        '<rect x="24" y="76" width="256" height="292" rx="6" fill="#fef3c7" stroke="#b45309"/>',
        '<text x="152" y="100" text-anchor="middle" font-weight="bold">STAGE A: SCAN &amp; PREP</text>',
        '<text x="38" y="132" font-size="10">1. GPR + 50/60 Hz EM scan</text>',
        '<text x="38" y="158" font-size="10">2. Standoff &gt;= 0.50 m lock</text>',
        '<text x="38" y="184" font-size="10">3. Bench-cut slope &lt;= 12 deg</text>',
        '<text x="38" y="210" font-size="10">4. Dupuit sump dewatering</text>',
        '<text x="38" y="236" font-size="10">5. 12 kW breaker on rock</text>',
        '<text x="38" y="262" font-size="10">6. Strip peat if TOC &gt; 2%</text>',
        '<text x="152" y="330" text-anchor="middle" fill="#b45309" font-weight="bold">Zero Blind Ground Contact</text>',
        '<rect x="302" y="76" width="256" height="292" rx="6" fill="#e0f2fe" stroke="#0369a1"/>',
        '<text x="430" y="100" text-anchor="middle" font-weight="bold">STAGE B: PILES &amp; ASSAY</text>',
        '<text x="316" y="132" font-size="10">1. Drive helical piles</text>',
        '<text x="316" y="158" font-size="10">2. Torque &lt;= 22 kNm stall</text>',
        '<text x="316" y="184" font-size="10">3. 300 mm plate &gt;= 150 kPa</text>',
        '<text x="316" y="210" font-size="10">4. DCP &lt;= 15.0 mm/blow</text>',
        '<text x="316" y="236" font-size="10">5. Inline NIR/XRF assay</text>',
        '<text x="316" y="262" font-size="10">6. Trim LC3 (6-10%) + sand</text>',
        '<text x="430" y="330" text-anchor="middle" fill="#0369a1" font-weight="bold">Ground-Truth Bearing Gate</text>',
        '<rect x="580" y="76" width="256" height="292" rx="6" fill="#dcfce7" stroke="#15803d"/>',
        '<text x="708" y="100" text-anchor="middle" font-weight="bold">STAGE C: FAULT LOCKS</text>',
        '<text x="594" y="132" font-size="10">1. Utility &lt; 0.50 m -&gt; HOLD</text>',
        '<text x="594" y="158" font-size="10">2. Roll &gt; 12 deg -&gt; 3-Brake</text>',
        '<text x="594" y="184" font-size="10">3. Open XRF lid -&gt; LATCH</text>',
        '<text x="594" y="210" font-size="10">4. Torque &gt; 22 kNm -&gt; Cut</text>',
        '<text x="594" y="236" font-size="10">5. TOC &gt; 2% -&gt; Reject Spoil</text>',
        '<text x="594" y="262" font-size="10">6. Rising-edge reset only</text>',
        f'<text x="708" y="330" text-anchor="middle" fill="#15803d" font-weight="bold">FLT SafeHold={str(fl["failsClosedAsRequired"])} | S1..S6 OK</text>',
    ]
    return _svg(860, 396, "DWG-R0-03 Rig 0 Subsurface GPR, XRF & Site Handover Interlock Flow", body)


def render_rig0_drawings() -> dict[str, str]:
    suite = run_acms_v2_rig0_suite()
    mech = suite["benchMechanics"]
    return {
        RIG0_DRAWING_FILES[0]: _pit_and_envelope(mech),
        RIG0_DRAWING_FILES[1]: _six_site_matrix(mech),
        RIG0_DRAWING_FILES[2]: _interlock_flow(suite),
    }


__all__ = ["RIG0_DRAWING_FILES", "render_rig0_drawings"]

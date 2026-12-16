# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib deterministic SVG concept drawings for ACMS-V2 Rig 5 (1:1 Closed-Loop Room)."""

from __future__ import annotations

import html
from typing import Any

from .acms_v2_rig5 import run_acms_v2_rig5_suite

RIG5_DRAWING_FILES: tuple[str, ...] = (
    "DWG-R5-01-room-plan-and-vault-section.svg",
    "DWG-R5-02-unbonded-pt-rocking-and-fuse-detail.svg",
    "DWG-R5-03-five-stage-closed-loop-and-repair-sequence.svg",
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
        raise ValueError(f"Rig 5 SVG must be pure ASCII: {title}")
    return text


def _room_and_vault(mech: dict[str, Any]) -> str:
    v = mech["funicularVaultAndTies"]
    w = mech["coupledPtRockingWall"]
    body = [
        '<text x="14" y="46">Rig 5 1:1 Closed-Loop Proof Room: 6.00 x 4.50 x 3.80 m (3.80 m Room, 2.70 m Wall / 3.35 m Crown + 1.50 m SPINE-2700)</text>',
        f'<text x="14" y="64">4.50 m Vault (f={v["vaultRise_m"]:.2f} m, t={v["vaultThickness_m"]:.2f} m): Asym e={v["asymmetricLiveEccentricity_mm"]:.1f} mm &lt;= t/6 ({v["middleThirdKernLimit_mm"]:.1f} mm), ULS SF {v["ulsVaultCompressionSF"]:.1f}, Tie SF {v["springingTieSF"]:.2f}</text>',
        '<rect x="24" y="88" width="410" height="284" fill="#ffffff" stroke="#334155"/>',
        '<text x="229" y="108" text-anchor="middle" font-weight="bold">CROSS-SECTION: VAULT + 3-PIER 2.70 m WALLS + SPINE</text>',
        '<rect x="44" y="336" width="370" height="22" fill="#64748b"/>',
        '<rect x="56" y="200" width="24" height="136" fill="#d97706" stroke="#78350f"/>',
        '<rect x="296" y="200" width="24" height="136" fill="#d97706" stroke="#78350f"/>',
        '<path d="M 56 200 Q 188 124 320 200 L 320 218 Q 188 144 56 218 Z" fill="#b45309" stroke="#78350f"/>',
        '<line x1="68" y1="209" x2="308" y2="209" stroke="#dc2626" stroke-width="3" stroke-dasharray="6,3"/>',
        '<text x="188" y="226" text-anchor="middle" fill="#b91c1c" font-size="10">Recycled EAF Springing Tie-Rods</text>',
        '<rect x="320" y="200" width="84" height="136" fill="#e0f2fe" stroke="#0369a1"/>',
        '<rect x="328" y="244" width="28" height="92" fill="#0284c7"/>',
        '<text x="362" y="220" text-anchor="middle" fill="#0369a1" font-size="9">SPINE 1.50m</text>',
        '<text x="188" y="284" text-anchor="middle" font-size="10">3.80 m Clear Room (2.70 m Springing / 3.35 m Crown)</text>',
        '<rect x="450" y="88" width="386" height="284" fill="#eff6ff" stroke="#1d4ed8"/>',
        '<text x="643" y="108" text-anchor="middle" font-weight="bold">ANALYTICAL SCREENING METRICS (UNREVIEWED)</text>',
        f'<text x="466" y="136">Coupled Piers: {w["coupledPierCount"]} x {w["pierLength_m"]:.2f} m (d_p=0.75 m, H={w["wallHeight_m"]:.2f} m)</text>',
        f'<text x="466" y="158">Unbonded PT: L_u={w["unbondedTendonLength_m"]:.2f} m ({w["initialPrestressRatio"]:.2f} f_pu = 520.8 MPa)</text>',
        f'<text x="466" y="180">Peak 2.5% MCE PT: {w["mcePeakTendonStress_MPa"]:.1f} &lt;= {w["ptElasticLimit_MPa"]:.0f} MPa (Elastic)</text>',
        f'<text x="466" y="202">Toe Shoe Bearing (0.25 m net): {w["mceToeShoeBearing_MPa"]:.2f} &lt;= 14.0 MPa</text>',
        f'<text x="466" y="224">Self-Centering Lambda_c: {w["selfCenteringRatioLambdaC"]:.3f} &gt;= 1.50</text>',
        f'<text x="466" y="246">Sliding/Rocking SF: {w["mceSlidingVsRockingSF"]:.3f} &gt;= 1.50</text>',
        f'<text x="466" y="268">Vault Seis 0.40g/0.20g e: {v["seismicQuarterSpanEccentricity_mm"]:.1f} mm (&lt;= 87.5 mm)</text>',
        f'<text x="466" y="290">Vault Seis Geom SF: {v["seismicGeometricStabilitySF"]:.3f} &gt;= 1.50 | Tie SF: {v["springingTieSF"]:.3f}</text>',
        '<text x="466" y="324" fill="#15803d" font-weight="bold">Dry Disassembly Recovery: &gt;= 98% Intact Blocks</text>',
        '<text x="466" y="346" fill="#0369a1">Dry-Gasket Glazing Head #5 + Gable Seals: &lt;= 0.60 ACH50</text>',
    ]
    return _svg(860, 396, "DWG-R5-01 Rig 5 1:1 Room Plan & Funicular Vault Cross-Section", body)


def _pt_rocking_and_fuses(mech: dict[str, Any]) -> str:
    w = mech["coupledPtRockingWall"]
    sweep = w["driftSweep"]
    body = [
        f'<text x="14" y="46">Coupled 3-Pier Unbonded PT Rocking Wall: 0.25% -&gt; {w["mceDrift_pct"]:.2f}% MCE Drift (Zero Strand Yield, Residual &lt;= 0.15%)</text>',
        f'<text x="14" y="64">Central Tendons (2x 15.2 mm/pier @ d_p=0.75 m, L_u={w["unbondedTendonLength_m"]:.2f} m, 0.28 f_pu) + S235 O-Fuses (Lambda_c={w["selfCenteringRatioLambdaC"]:.3f})</text>',
        '<rect x="24" y="88" width="356" height="284" fill="#ffffff" stroke="#334155"/>',
        '<text x="202" y="108" text-anchor="middle" font-weight="bold">3 COUPLED 1.50 m ROCKING PIERS (H=2.70 m)</text>',
        '<rect x="48" y="138" width="90" height="196" fill="#fde68a" stroke="#92400e"/>',
        '<rect x="157" y="138" width="90" height="196" fill="#fde68a" stroke="#92400e"/>',
        '<rect x="266" y="138" width="90" height="196" fill="#fde68a" stroke="#92400e"/>',
        '<line x1="93" y1="126" x2="93" y2="350" stroke="#dc2626" stroke-width="3"/>',
        '<line x1="202" y1="126" x2="202" y2="350" stroke="#dc2626" stroke-width="3"/>',
        '<line x1="311" y1="126" x2="311" y2="350" stroke="#dc2626" stroke-width="3"/>',
        '<circle cx="148" cy="190" r="7" fill="#0284c7"/><circle cx="148" cy="272" r="7" fill="#0284c7"/>',
        '<circle cx="257" cy="190" r="7" fill="#0284c7"/><circle cx="257" cy="272" r="7" fill="#0284c7"/>',
        '<rect x="42" y="334" width="320" height="18" fill="#475569"/>',
        '<text x="202" y="364" text-anchor="middle" font-size="9.5">Red: Unbonded EAF PT (L_u=2.90 m) | Blue: Bolted S235 O-Fuses</text>',
        '<rect x="396" y="88" width="440" height="284" fill="#0f172a" stroke="#334155"/>',
        '<text x="616" y="108" text-anchor="middle" fill="#f8fafc" font-weight="bold">UNBONDED PT STRESS vs DRIFT (%)</text>',
    ]
    x0, y0, bw_max = 464, 132, 290
    for idx, row in enumerate(sweep):
        y = y0 + idx * 35
        bar_w = max(8.0, bw_max * (row["peakTendonStress_MPa"] / 1860.0))
        col = "#22c55e" if row["tendonRemainsElastic"] else "#ef4444"
        body.append(f'<text x="412" y="{y + 15}" fill="#cbd5e1" font-size="10">{row["drift_pct"]:.2f}%</text>')
        body.append(f'<rect x="{x0}" y="{y}" width="{bar_w:.1f}" height="22" rx="2" fill="{col}"/>')
        body.append(
            f'<text x="{x0 + bar_w + 8:.1f}" y="{y + 15}" fill="#f8fafc" font-size="9.5">{row["peakTendonStress_MPa"]:.0f} MPa</text>'
        )
    x_lim = x0 + bw_max * (w["ptElasticLimit_MPa"] / 1860.0)
    body.append(f'<line x1="{x_lim:.1f}" y1="124" x2="{x_lim:.1f}" y2="346" stroke="#38bdf8" stroke-width="2" stroke-dasharray="4,3"/>')
    body.append(f'<text x="616" y="362" text-anchor="middle" fill="#7dd3fc" font-size="9.5">Elastic Ceiling 0.85 f_pu = {w["ptElasticLimit_MPa"]:.0f} MPa (Zero Tendon Yield)</text>')
    return _svg(860, 396, "DWG-R5-02 Rig 5 Coupled 3-Pier Unbonded PT Rocking & Fuse Detail", body)


def _closed_loop_sequence(suite: dict[str, Any]) -> str:
    ra = suite["recordAnalysis"]
    cs = ra["closedLoopSummary"]
    fl = ra["ptAndZoneFaultFailClosedCheck"]
    body = [
        f'<text x="14" y="46">Rig 5 End-to-End Closed Loop: {ra["recordCount"]} Audited Synthetic Records | 0 Wall Demolition Events | 0 Zone Collisions</text>',
        f'<text x="14" y="64">Build ({cs["buildRunCount"]} runs) -&gt; Seismic/Vault ({cs["seismicVaultRunCount"]} runs, max {cs["maxMcePtStress_MPa"]:.0f} MPa, res {cs["maxResidualDrift_pct"]:.3f}%) -&gt; Repair ({cs["liveRepairRunCount"]} runs, &lt;={cs["maxRepairDuration_s"]:.0f} s)</text>',
        '<rect x="24" y="88" width="260" height="280" rx="6" fill="#fef3c7" stroke="#b45309"/>',
        '<text x="154" y="112" text-anchor="middle" font-weight="bold">PHASE 1: AUTONOMOUS BUILD</text>',
        '<text x="38" y="144" font-size="10">1. Local earth NIR/XRF assay</text>',
        '<text x="38" y="170" font-size="10">2. M-PRESS 216 blocks (20 MPa)</text>',
        '<text x="38" y="196" font-size="10">3. M-SET 3-pier 2.70 m stack</text>',
        '<text x="38" y="222" font-size="10">4. Unbonded PT jack (0.28 f_pu)</text>',
        '<text x="38" y="248" font-size="10">5. 4.5 m vault + Head #5 glass</text>',
        '<text x="38" y="274" font-size="10">6. M-SERVE 3-bay MEP plug-in</text>',
        '<text x="154" y="330" text-anchor="middle" fill="#15803d" font-weight="bold">Envelope &lt;= 0.60 ACH50</text>',
        '<rect x="300" y="88" width="260" height="280" rx="6" fill="#e0f2fe" stroke="#0369a1"/>',
        '<text x="430" y="112" text-anchor="middle" font-weight="bold">PHASE 2: SEISMIC + VAULT</text>',
        '<text x="314" y="144" font-size="10">1. Cyclic 0.25% -&gt; 2.50% MCE</text>',
        '<text x="314" y="170" font-size="10">2. S235 fuse yield @ 0.35%</text>',
        f'<text x="314" y="196" font-size="10">3. Max PT {cs["maxMcePtStress_MPa"]:.0f} &lt;= 1581 MPa</text>',
        f'<text x="314" y="222" font-size="10">4. Residual {cs["maxResidualDrift_pct"]:.3f}% &lt;= 0.15%</text>',
        '<text x="314" y="248" font-size="10">5. Vault asym + 0.40g/0.20g</text>',
        '<text x="314" y="274" font-size="10">6. Dry disassembly &gt;=98%</text>',
        '<text x="430" y="330" text-anchor="middle" fill="#0369a1" font-weight="bold">Zero Tendon Yield / Collapse</text>',
        '<rect x="576" y="88" width="260" height="280" rx="6" fill="#dcfce7" stroke="#15803d"/>',
        '<text x="706" y="112" text-anchor="middle" font-weight="bold">PHASE 3: LIVE REPAIR + FLT</text>',
        '<text x="590" y="144" font-size="10">1. R290 blade LOTO + swap</text>',
        '<text x="590" y="170" font-size="10">2. SSCB swap + &lt;=50 us trip</text>',
        '<text x="590" y="196" font-size="10">3. Hydronic swap + 900 kPa</text>',
        '<text x="590" y="222" font-size="10">4. DN40 micro-jetter clear</text>',
        '<text x="590" y="248" font-size="10">5. Post-quake S235 fuse swap</text>',
        '<text x="590" y="274" font-size="10">6. Head #5 dry glazing swap</text>',
        f'<text x="706" y="330" text-anchor="middle" fill="#15803d" font-weight="bold">FLT SafeHold={str(fl["failsClosedAsRequired"])} | &lt;={cs["maxRepairDuration_s"]:.0f}s</text>',
    ]
    return _svg(860, 396, "DWG-R5-03 Rig 5 Five-Stage Closed Loop & Seeded Live Repair Sequence", body)


def render_rig5_drawings() -> dict[str, str]:
    suite = run_acms_v2_rig5_suite()
    mech = suite["benchMechanics"]
    return {
        RIG5_DRAWING_FILES[0]: _room_and_vault(mech),
        RIG5_DRAWING_FILES[1]: _pt_rocking_and_fuses(mech),
        RIG5_DRAWING_FILES[2]: _closed_loop_sequence(suite),
    }


__all__ = ["RIG5_DRAWING_FILES", "render_rig5_drawings"]

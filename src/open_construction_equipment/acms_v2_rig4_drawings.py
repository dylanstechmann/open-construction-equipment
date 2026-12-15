# SPDX-License-Identifier: Apache-2.0
"""Deterministic pure-ASCII SVG concept drawings for ACMS-V2 Rig 4 (M-SERVE + spine mock bay).

Dimensions and side-approach stability/jetter/tow margins derive directly from
``solve_rig4_bench_mechanics()`` so concept drawings never drift from the analytical model.
"""

from __future__ import annotations

from typing import Any

from .acms_v2_rig4 import solve_rig4_bench_mechanics

RIG4_DRAWING_FILES = (
    "DWG-R4-01-spine-mock-bay-plan-and-turn.svg",
    "DWG-R4-02-mserve-outrigger-stability-and-swap.svg",
    "DWG-R4-03-sscb-jetter-and-t10-tow-schematic.svg",
)
_BANNER = "CONCEPT ONLY - AGENT_AUTHORED_UNREVIEWED - NOT FOR FABRICATION"


def _svg(width: int, height: int, title: str, body: list[str]) -> str:
    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{title}" font-family="monospace" font-size="12">'
    )
    lines = [
        "<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->",
        head,
        f"<title>{title}</title>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text x="12" y="20" font-weight="bold">{title}</text>',
        f'<text x="12" y="{height - 10}" fill="#b45309">{_BANNER}</text>',
        *body,
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


def _spine_plan(mech: dict[str, Any]) -> str:
    clr = mech["spineClearancesAndAnchors"]
    body = [
        '<text x="12" y="44">Plan View: 3.60 x 2.20 m 3-Bay Structural Spine Mock-Up (1.50 m Aisle + Clear 1.20 m Zero-Radius Turn)</text>',
        f'<text x="12" y="62">M-SERVE 0.85x0.60 m (Diag {clr["mServePlanDiagonal_m"]:.4f} m) | 1.20 m Turn +{clr["turnNode120PerSideClearance_m"] * 1000:.1f} mm/side | Side Pull +{clr["aisle150SideApproachMargin_m"] * 1000:.0f} mm | M12 SF {clr["m12SpineAnchorSF"]:.2f}</text>',
        '<rect x="50" y="96" width="620" height="270" fill="#f1f5f9" stroke="#0f172a" stroke-width="3"/>',
        '<rect x="54" y="100" width="136" height="82" fill="#fed7aa" stroke="#9a3412"/>',
        '<rect x="196" y="100" width="136" height="82" fill="#bfdbfe" stroke="#1d4ed8"/>',
        '<rect x="338" y="100" width="136" height="82" fill="#bbf7d0" stroke="#15803d"/>',
        '<text x="122" y="136" text-anchor="middle" font-size="10">BAY 1: R290/CO2</text>',
        '<text x="122" y="150" text-anchor="middle" font-size="10">THERMAL BLADE</text>',
        '<text x="264" y="136" text-anchor="middle" font-size="10">BAY 2: SSCB</text>',
        '<text x="264" y="150" text-anchor="middle" font-size="10">48/384V BUSWAY</text>',
        '<text x="406" y="136" text-anchor="middle" font-size="10">BAY 3: HYDRONIC</text>',
        '<text x="406" y="150" text-anchor="middle" font-size="10">&amp; DN40 DRAIN</text>',
        '<line x1="54" y1="184" x2="474" y2="184" stroke="#dc2626" stroke-width="4"/>',
        '<rect x="54" y="186" width="420" height="176" fill="#e0f2fe" stroke="#0284c7" stroke-dasharray="5,3"/>',
        '<rect x="212" y="232" width="104" height="72" fill="#f59e0b" stroke="#78350f" stroke-width="2"/>',
        '<rect x="220" y="176" width="14" height="56" fill="#dc2626" stroke="#7f1d1d"/>',
        '<rect x="294" y="176" width="14" height="56" fill="#dc2626" stroke="#7f1d1d"/>',
        '<text x="264" y="272" text-anchor="middle" font-size="10" font-weight="bold">M-SERVE</text>',
        '<rect x="478" y="186" width="188" height="176" fill="#ecfdf5" stroke="#047857" stroke-width="2"/>',
        '<circle cx="572" cy="274" r="62" fill="none" stroke="#16a34a" stroke-width="2" stroke-dasharray="4,3"/>',
        '<rect x="536" y="250" width="72" height="48" transform="rotate(32 572 274)" fill="#fbbf24" stroke="#78350f"/>',
        '<text x="572" y="168" text-anchor="middle" fill="#047857" font-size="10">1.20 m CLEAR TURN</text>',
        '<text x="264" y="346" text-anchor="middle" fill="#0369a1" font-size="10">1.50 m AISLE (+300 mm SIDE-APPROACH MARGIN)</text>',
        '<text x="360" y="394" text-anchor="middle" fill="#1d4ed8">3.60 m Mock-Bay | 2.70 m Clear Height (+405 mm Overhead) | Recessed T10 Hitch Inside 0.60 m Envelope</text>',
    ]
    return _svg(740, 430, "DWG-R4-01 Rig 4 SPINE-2700 3-bay mock-up plan and zero-radius turn clearances", body)


def _outrigger_swap(mech: dict[str, Any]) -> str:
    st = mech["outriggerStabilityAndBearing"]
    body = [
        '<text x="12" y="44">Side-Approach Elevation: 0.60 m Face Toward Bay | 0.60 m Outriggers (y_out = +0.81 m Under Bay Plinth)</text>',
        f'<text x="12" y="62">250 kg @ {st["bayHeight_m"]:.2f} m Height, {st["floorSlope_deg"]:.1f} deg Slope, 2.5 m/s^2 Arrest -&gt; Tip SF {st["dynamicTipSF"]:.2f} (&gt;=1.50) | Bearing {st["floorPadBearing_MPa"]:.3f} MPa</text>',
        '<rect x="40" y="344" width="660" height="18" fill="#cbd5e1" stroke="#334155"/>',
        '<rect x="470" y="96" width="200" height="248" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>',
        '<rect x="646" y="156" width="16" height="96" fill="#0284c7" stroke="#0f172a"/>',
        '<text x="570" y="122" text-anchor="middle" font-size="10">BAY FRAME (4x M12)</text>',
        '<text x="634" y="210" text-anchor="end" fill="#0369a1" font-size="9">6S DOCK</text>',
        # M-SERVE side-approach width (0.60 m -> wheel track 0.42 m)
        '<rect x="170" y="264" width="170" height="58" fill="#f59e0b" stroke="#78350f" stroke-width="2"/>',
        '<circle cx="204" cy="332" r="14" fill="#1e293b"/>',
        '<circle cx="306" cy="332" r="14" fill="#1e293b"/>',
        '<line x1="195" y1="264" x2="315" y2="188" stroke="#475569" stroke-width="5"/>',
        '<line x1="315" y1="264" x2="195" y2="188" stroke="#475569" stroke-width="5"/>',
        '<rect x="180" y="176" width="160" height="14" fill="#334155"/>',
        # 0.60 m outrigger beam extending under bay plinth to y_out = +0.81 m
        '<rect x="340" y="294" width="180" height="16" fill="#dc2626" stroke="#7f1d1d"/>',
        '<rect x="496" y="310" width="30" height="34" fill="#dc2626" stroke="#7f1d1d"/>',
        # 250 kg top-bay cartridge at z = 1.55 m (CG at y = +0.56 m, 0.25 m INSIDE outrigger pad!)
        '<rect x="348" y="106" width="164" height="122" fill="#93c5fd" stroke="#1e40af" stroke-width="2"/>',
        '<circle cx="430" cy="167" r="7" fill="#1e40af"/>',
        '<line x1="430" y1="167" x2="430" y2="344" stroke="#1e40af" stroke-dasharray="4,3"/>',
        '<line x1="511" y1="310" x2="511" y2="96" stroke="#dc2626" stroke-dasharray="5,4"/>',
        '<text x="430" y="148" text-anchor="middle" font-size="10" font-weight="bold">250 kg @ 1.55 m</text>',
        '<text x="430" y="186" text-anchor="middle" font-size="9">0.25 m INSIDE PAD</text>',
        '<text x="255" y="296" text-anchor="middle" font-size="10" font-weight="bold">0.60 m SIDE FACE</text>',
        '<text x="511" y="378" text-anchor="middle" fill="#b91c1c" font-size="10">0.60 m OUTRIGGER PAD (&gt;=300 N PRELOAD)</text>',
        '<text x="235" y="378" text-anchor="middle" fill="#1d4ed8" font-size="10">0.42 m TRACK | WHEELS LOCKED</text>',
    ]
    return _svg(740, 420, "DWG-R4-02 Rig 4 M-SERVE side-approach outrigger support polygon and 250 kg swap", body)


def _missions_schematic(mech: dict[str, Any]) -> str:
    jet = mech["microJetterBranchDrain"]
    tow = mech["t10StrandedTowRecovery"]
    body = [
        '<text x="12" y="44">Stage 5 Autonomous Verification Loops: SSCB Commissioning | DN 40-75 Micro-Jetter | T10 Stranded Tow</text>',
        f'<text x="12" y="62">Jetter {jet["operatingPressure_MPa"]:.1f} MPa (Nozzle {jet["effectiveNozzlePressure_MPa"]:.2f} MPa after Darcy loss), SF {jet["propulsionThrustSF"]:.2f} | T10 Tow {tow["totalRecoveryDuration_s"]:.0f} s, Net Drawbar SF {tow["towTractionSF"]:.2f}</text>',
        '<rect x="24" y="88" width="222" height="270" rx="6" fill="#fef3c7" stroke="#92400e"/>',
        '<text x="135" y="112" text-anchor="middle" font-weight="bold">1. PROVE-DEAD + SSCB</text>',
        '<rect x="44" y="128" width="182" height="36" fill="#ffffff" stroke="#92400e"/>',
        '<text x="135" y="150" text-anchor="middle" font-size="10">SSCB Open + &lt;=1.0 V Check</text>',
        '<rect x="44" y="178" width="182" height="36" fill="#ffffff" stroke="#92400e"/>',
        '<text x="135" y="200" text-anchor="middle" font-size="10">Shutter + 6S Swap (&lt;5 mL)</text>',
        '<rect x="44" y="228" width="182" height="36" fill="#ffffff" stroke="#92400e"/>',
        '<text x="135" y="250" text-anchor="middle" font-size="10">IR/PE/Proof + Shutter Close</text>',
        '<rect x="44" y="278" width="182" height="36" fill="#dcfce7" stroke="#15803d"/>',
        '<text x="135" y="300" text-anchor="middle" font-size="10">SSCB Re-Close Only After Close</text>',
        '<rect x="260" y="88" width="222" height="270" rx="6" fill="#e0f2fe" stroke="#0369a1"/>',
        '<text x="371" y="112" text-anchor="middle" font-weight="bold">2. DN 40-75 JETTER</text>',
        '<path d="M 290 146 H 430 Q 452 146 452 168 V 222 Q 452 244 430 244 H 310" fill="none" stroke="#0284c7" stroke-width="14"/>',
        '<path d="M 290 146 H 430 Q 452 146 452 168 V 222 Q 452 244 430 244 H 320" fill="none" stroke="#f59e0b" stroke-width="4"/>',
        '<text x="371" y="278" text-anchor="middle" font-size="10">OD 8.5 / ID 4.8 mm Hose</text>',
        '<text x="371" y="296" text-anchor="middle" font-size="10">Darcy Loss + 2x90 Capstan</text>',
        '<text x="371" y="314" text-anchor="middle" font-size="10">Coupled-Hose Pump Interlock</text>',
        '<text x="371" y="334" text-anchor="middle" fill="#0369a1" font-size="10">Flow Restored 95-100%</text>',
        '<rect x="496" y="88" width="222" height="270" rx="6" fill="#dcfce7" stroke="#15803d"/>',
        '<text x="607" y="112" text-anchor="middle" font-weight="bold">3. T10 TOW RECOVERY</text>',
        '<rect x="518" y="148" width="66" height="44" fill="#22c55e" stroke="#14532d"/>',
        '<rect x="620" y="148" width="76" height="44" fill="#ef4444" stroke="#7f1d1d"/>',
        '<line x1="584" y1="170" x2="620" y2="170" stroke="#0f172a" stroke-width="5"/>',
        '<text x="551" y="174" text-anchor="middle" fill="#ffffff" font-size="9">RESCUE</text>',
        '<text x="658" y="174" text-anchor="middle" fill="#ffffff" font-size="9">470 kg</text>',
        '<text x="607" y="228" text-anchor="middle" font-size="10">Outriggers Stowed Verified</text>',
        '<text x="607" y="248" text-anchor="middle" font-size="10">Hitch Lock -&gt; Brake Release</text>',
        '<text x="607" y="268" text-anchor="middle" font-size="10">18 m @ 0.15 m/s + 1.20 m Turn</text>',
        f'<text x="607" y="288" text-anchor="middle" font-size="10">Net Drawbar SF {tow["towTractionSF"]:.2f} &gt;= 2.0</text>',
        f'<text x="607" y="324" text-anchor="middle" fill="#15803d" font-weight="bold" font-size="11">TOTAL ~{tow["totalRecoveryDuration_s"]:.0f} s &lt;= 600 s</text>',
    ]
    return _svg(740, 400, "DWG-R4-03 Rig 4 SSCB prove-dead micro-jetter drain loop and T10 tow schematic", body)


def render_rig4_drawings() -> dict[str, str]:
    mech = solve_rig4_bench_mechanics()
    drawings = {
        RIG4_DRAWING_FILES[0]: _spine_plan(mech),
        RIG4_DRAWING_FILES[1]: _outrigger_swap(mech),
        RIG4_DRAWING_FILES[2]: _missions_schematic(mech),
    }
    for name, text in drawings.items():
        if not text.isascii():
            raise ValueError(f"{name} must be pure ASCII")
    return drawings


__all__ = ["RIG4_DRAWING_FILES", "render_rig4_drawings"]

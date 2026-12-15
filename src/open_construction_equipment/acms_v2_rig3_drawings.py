# SPDX-License-Identifier: Apache-2.0
"""Deterministic pure-ASCII SVG concept drawings for ACMS-V2 Rig 3 (M-SET truss & placement bench).

Dimensions, structural margins, and seated residuals derive directly from ``acms_v2_rig3``
so concept drawings never drift from the analytical model.
"""

from __future__ import annotations

import math
from typing import Any

from .acms_v2_rig3 import run_acms_v2_rig3_suite

RIG3_DRAWING_FILES = (
    "DWG-R3-01-truss-bay-and-mast-elevation.svg",
    "DWG-R3-02-block-gripper-and-glazing-head.svg",
    "DWG-R3-03-dual-tracker-ft-closing-loop.svg",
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


def _truss_elevation(mech: dict[str, Any]) -> str:
    c6 = mech["spanCases"][0]
    c22 = mech["spanCases"][2]
    body = [
        '<text x="12" y="44">Side Elevation: 6.0 m M-SET Open-Web Triangular Truss Proof Bay (3x CHS 88.9x5.0 mm + Midspan M20 Splice)</text>',
        f'<text x="12" y="62">6 m Live {c6["totalLiveDeflection_m"] * 1000:.3f} mm (Bend {c6["bendingDeflection_m"] * 1000:.3f} + Shear {c6["shearLagDeflection_m"] * 1000:.3f} + Splice {c6["boltedSpliceDeflection_m"] * 1000:.3f}) | 22 m 20K Bow {c22["solar20KThermalBow_m"] * 1000:.2f} mm | Chord SF {c22["topChordBucklingSF"]:.2f}</text>',
        '<rect x="40" y="352" width="680" height="18" fill="#cbd5e1" stroke="#334155"/>',
        '<rect x="90" y="102" width="32" height="250" fill="#475569" stroke="#0f172a"/>',
        '<rect x="638" y="102" width="32" height="250" fill="#475569" stroke="#0f172a"/>',
        '<rect x="82" y="198" width="48" height="16" fill="#dc2626" stroke="#7f1d1d"/>',
        '<rect x="630" y="198" width="48" height="16" fill="#dc2626" stroke="#7f1d1d"/>',
        '<rect x="122" y="114" width="516" height="14" fill="#1d4ed8" stroke="#0f172a"/>',
        '<rect x="122" y="190" width="516" height="14" fill="#1d4ed8" stroke="#0f172a"/>',
        *[
            f'<line x1="{122 + i * 86}" y1="190" x2="{122 + i * 86 + 43}" y2="128" stroke="#334155" stroke-width="4"/>'
            f'<line x1="{122 + i * 86 + 43}" y1="128" x2="{122 + (i + 1) * 86}" y2="190" stroke="#334155" stroke-width="4"/>'
            for i in range(6)
        ],
        '<rect x="374" y="106" width="12" height="84" fill="#f59e0b" stroke="#78350f"/>',
        '<rect x="278" y="204" width="104" height="30" fill="#0ea5e9" stroke="#0f172a"/>',
        '<rect x="318" y="234" width="24" height="54" fill="#64748b" stroke="#0f172a"/>',
        '<rect x="294" y="288" width="72" height="16" fill="#0f766e" stroke="#0f172a"/>',
        '<rect x="298" y="304" width="64" height="36" fill="#d6b48c" stroke="#78350f"/>',
        '<polygon points="62,352 74,316 86,352" fill="#22c55e" stroke="#14532d"/>',
        '<polygon points="674,352 686,316 698,352" fill="#22c55e" stroke="#14532d"/>',
        '<line x1="74" y1="316" x2="330" y2="288" stroke="#22c55e" stroke-dasharray="6,4" stroke-width="2"/>',
        '<line x1="686" y1="316" x2="330" y2="288" stroke="#22c55e" stroke-dasharray="6,4" stroke-width="2"/>',
        '<text x="380" y="96" text-anchor="middle" fill="#b45309" font-size="10">TOP-OFFSET M20 SPLICE</text>',
        '<text x="330" y="223" text-anchor="middle" fill="#ffffff" font-size="10">TROLLEY + Z-SERVO</text>',
        '<text x="330" y="326" text-anchor="middle" font-size="9">150 kg BLOCK</text>',
        '<text x="74" y="306" text-anchor="middle" fill="#15803d" font-size="10">TS-A</text>',
        '<text x="686" y="306" text-anchor="middle" fill="#15803d" font-size="10">TS-B</text>',
        '<text x="380" y="392" text-anchor="middle" fill="#1d4ed8">6.0 m Proof Bay (7.5 x 3.0 x 4.2 m Rig Envelope) | Dual Total-Station LOS + Climbing Pawls</text>',
    ]
    return _svg(760, 430, "DWG-R3-01 Rig 3 M-SET 6m open-web truss bay and climbing mast elevation", body)


def _gripper_and_glazing(mech: dict[str, Any]) -> str:
    g = mech["nonSpallingBlockGripper"]
    gl = mech["envelopeGlazingFinishHead"]
    body = [
        '<text x="12" y="44">Quick-Change Heads: Left = Non-Spalling Green-Block Gripper | Right = Dry-Gasket Glazing/Door Head (#5)</text>',
        f'<text x="12" y="62">Block {g["requiredPinchForcePerSide_N"]:.0f} N/side -&gt; {g["padContactStress_MPa"]:.4f} MPa (&lt;=0.20, SF {g["greenBlockSpallSF"]:.1f}) | Glazing Peel SF {gl["vacuumNormalPeelSF"]:.2f} / V-Fric SF {gl["vacuumVerticalFrictionSF"]:.2f} + Sill Lip</text>',
        '<rect x="30" y="84" width="330" height="310" fill="#f8fafc" stroke="#cbd5e1"/>',
        '<text x="195" y="106" text-anchor="middle" font-weight="bold">HEAD #1: GREEN BLOCK GRIPPER</text>',
        '<rect x="135" y="122" width="120" height="22" fill="#334155" stroke="#0f172a"/>',
        '<rect x="92" y="144" width="24" height="128" fill="#0f766e" stroke="#0f172a"/>',
        '<rect x="274" y="144" width="24" height="128" fill="#0f766e" stroke="#0f172a"/>',
        '<rect x="116" y="176" width="12" height="72" fill="#f59e0b" stroke="#78350f"/>',
        '<rect x="262" y="176" width="12" height="72" fill="#f59e0b" stroke="#78350f"/>',
        '<rect x="128" y="168" width="134" height="106" fill="#d6b48c" stroke="#78350f"/>',
        '<rect x="169" y="168" width="52" height="106" fill="#ffffff" stroke="#78350f" stroke-dasharray="4,3"/>',
        '<rect x="179" y="144" width="32" height="86" fill="#dc2626" stroke="#7f1d1d"/>',
        '<polygon points="128,312 152,312 162,294 228,294 238,312 262,312 262,368 128,368" fill="#b89468" stroke="#78350f"/>',
        '<text x="195" y="190" text-anchor="middle" fill="#ffffff" font-size="9">CORE</text>',
        '<text x="195" y="202" text-anchor="middle" fill="#ffffff" font-size="9">LOCK</text>',
        '<text x="195" y="344" text-anchor="middle" font-size="10">30-deg KEY (8.66 mm LEAD-IN)</text>',
        '<rect x="380" y="84" width="350" height="310" fill="#f8fafc" stroke="#cbd5e1"/>',
        '<text x="555" y="106" text-anchor="middle" font-weight="bold">HEAD #5: GLAZING / DOOR CASSETTE</text>',
        '<rect x="445" y="126" width="220" height="220" fill="#bae6fd" stroke="#0369a1" stroke-width="5"/>',
        '<rect x="457" y="138" width="196" height="196" fill="#e0f2fe" stroke="#0284c7" stroke-dasharray="5,3"/>',
        '<circle cx="505" cy="186" r="22" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>',
        '<circle cx="605" cy="186" r="22" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>',
        '<circle cx="505" cy="286" r="22" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>',
        '<circle cx="605" cy="286" r="22" fill="#0f172a" stroke="#38bdf8" stroke-width="2"/>',
        '<rect x="440" y="346" width="230" height="14" fill="#334155" stroke="#0f172a"/>',
        '<text x="555" y="240" text-anchor="middle" font-size="11">1.20 x 2.10 m (110 kg)</text>',
        '<text x="555" y="256" text-anchor="middle" font-size="10">DUAL-LIP DRY EPDM GASKET</text>',
        '<text x="555" y="376" text-anchor="middle" fill="#1d4ed8" font-size="10">ZERO WET CAULK | 6x PROGRESSIVE CAM LATCH</text>',
    ]
    return _svg(760, 430, "DWG-R3-02 Rig 3 non-spalling block gripper and dry-gasket glazing head", body)


def _closing_loop(suite: dict[str, Any]) -> str:
    mech = suite["benchMechanics"]
    c22 = mech["spanCases"][2]
    t50 = suite["recordAnalysis"]["consecutive50Summary"]
    seated_max = max(t50["maxSeatedXyError_mm"], t50["maxSeatedZError_mm"])
    stages = [
        ("0. Open-Loop Frame + 20K Bow + Wind", 20.0, "#dc2626", "20.0 mm worst-case entry"),
        ("1. Dual Total-Station 200 Hz Loop", 1.10, "#ea580c", "~1.10 mm optical residual"),
        ("2. Local AprilTag 30 Hz Approach", 0.42, "#ca8a04", "~0.42 mm (&lt;&lt; 8.66 mm key)"),
        ("3. 6-DOF F/T Shear-Key (50-Trial Max)", seated_max, "#16a34a", f"{seated_max:.4f} mm (&lt;= 0.20 mm gate)"),
    ]
    body = [
        '<text x="12" y="44">Three-Stage Zero-Operator Metrology Cascade (+/-20 mm Open-Loop -&gt; &lt;= 0.20 mm Seated, 50 Trials)</text>',
        f'<text x="12" y="62">22 m Combined Open-Loop Z Error {c22["combinedOpenLoopZDisturbance_m"] * 1000:.2f} mm | Dual-Tracker Loss -&gt; Hard SAFE_HOLD (0 Collisions)</text>',
    ]
    x0, w_max = 285.0, 410.0
    log_min, log_max = math.log10(0.05), math.log10(20.0)
    for idx, (label, err_mm, color, note) in enumerate(stages):
        y = 98 + idx * 58
        frac = (math.log10(max(0.05, err_mm)) - log_min) / (log_max - log_min)
        bar_w = max(24.0, w_max * frac)
        body.append(f'<text x="12" y="{y + 18}" font-size="11">{label}</text>')
        body.append(f'<rect x="{x0:.1f}" y="{y}" width="{bar_w:.1f}" height="28" rx="4" fill="{color}"/>')
        body.append(f'<text x="{x0 + bar_w + 8:.1f}" y="{y + 18}" font-size="10">{note}</text>')
    gate_frac = (math.log10(0.20) - log_min) / (log_max - log_min)
    gx = x0 + w_max * gate_frac
    body.append(f'<line x1="{gx:.1f}" y1="86" x2="{gx:.1f}" y2="336" stroke="#15803d" stroke-width="2" stroke-dasharray="5,4"/>')
    body.append(f'<text x="{gx:.1f}" y="352" text-anchor="middle" fill="#15803d" font-size="10">0.20 mm GATE</text>')
    return _svg(740, 390, "DWG-R3-03 Rig 3 dual total-station AprilTag and F-T closing cascade", body)


def render_rig3_drawings() -> dict[str, str]:
    suite = run_acms_v2_rig3_suite()
    mech = suite["benchMechanics"]
    drawings = {
        RIG3_DRAWING_FILES[0]: _truss_elevation(mech),
        RIG3_DRAWING_FILES[1]: _gripper_and_glazing(mech),
        RIG3_DRAWING_FILES[2]: _closing_loop(suite),
    }
    for name, text in drawings.items():
        if not text.isascii():
            raise ValueError(f"{name} must be pure ASCII")
    return drawings


__all__ = ["RIG3_DRAWING_FILES", "render_rig3_drawings"]

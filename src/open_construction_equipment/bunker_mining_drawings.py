# SPDX-License-Identifier: Apache-2.0
"""Pure-stdlib, pure-ASCII, CSP-safe dimensioned engineering SVG blueprints for Wave 32 Bunker & Mining.

Emits 6 standalone or embeddable vector engineering drawings (DWG-BM-01..06) using
strictly presentation attributes (zero <style>, zero inline style=, zero external URLs).
All drawings are CONCEPT ONLY (SIMULATED_UNREVIEWED); never fabrication or construction drawings.
"""

from __future__ import annotations

import html
from typing import Any
import xml.etree.ElementTree as ET

from .geohazard_rural import reject_private_location_data

BUNKER_MINING_DRAWING_FILES: tuple[str, ...] = (
    "DWG-BM-01-bunker-multiscale-plans.svg",
    "DWG-BM-02-bunker-sections-and-shoring.svg",
    "DWG-BM-03-earthmoving-fleet-orthographics.svg",
    "DWG-BM-04-surface-quarry-and-processing-flow.svg",
    "DWG-BM-05-underground-mining-and-adit-blueprint.svg",
    "DWG-BM-06-spoil-nrv-and-tco-curves.svg",
)


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def _svg_open(w: int, h: int, title_code: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        f'  <rect x="0" y="0" width="{w}" height="{h}" fill="#0c1219"/>',
        f'  <rect x="8" y="8" width="{w - 16}" height="{h - 16}" fill="none" stroke="#334155" stroke-width="1.5"/>',
        f'  <rect x="8" y="8" width="{w - 16}" height="44" fill="#131e2a" stroke="#334155" stroke-width="1"/>',
        f'  <text x="20" y="28" fill="#38bdf8" font-family="monospace" font-size="14" font-weight="bold">{_esc(title_code)} | {_esc(subtitle)}</text>',
        '  <text x="20" y="44" fill="#fbbf24" font-family="monospace" font-size="10">CONCEPT ONLY (SIMULATED_UNREVIEWED / NOT FOR CONSTRUCTION OR FABRICATION / SI UNITS)</text>',
    ]


def _svg_close(lines: list[str], w: int, h: int, footer: str) -> str:
    lines.append(f'  <rect x="8" y="{h - 32}" width="{w - 16}" height="24" fill="#131e2a" stroke="#334155" stroke-width="1"/>')
    lines.append(f'  <text x="20" y="{h - 16}" fill="#94a3b8" font-family="monospace" font-size="9.5">{_esc(footer)}</text>')
    lines.append("</svg>")
    out = "\n".join(lines) + "\n"
    if not out.isascii():
        raise ValueError("generated blueprint SVG must remain pure ASCII")
    ET.fromstring(out)
    return out


def _dim_h(lines: list[str], x1: float, x2: float, y: float, label: str, color: str = "#38bdf8") -> None:
    lines.append(f'  <line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="1"/>')
    lines.append(f'  <line x1="{x1:.1f}" y1="{y - 5:.1f}" x2="{x1:.1f}" y2="{y + 5:.1f}" stroke="{color}" stroke-width="1"/>')
    lines.append(f'  <line x1="{x2:.1f}" y1="{y - 5:.1f}" x2="{x2:.1f}" y2="{y + 5:.1f}" stroke="{color}" stroke-width="1"/>')
    mx = (x1 + x2) / 2.0
    lines.append(f'  <text x="{mx:.1f}" y="{y - 4:.1f}" text-anchor="middle" fill="{color}" font-family="monospace" font-size="9.5">{_esc(label)}</text>')


def _dim_v(lines: list[str], x: float, y1: float, y2: float, label: str, color: str = "#38bdf8") -> None:
    lines.append(f'  <line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="1"/>')
    lines.append(f'  <line x1="{x - 5:.1f}" y1="{y1:.1f}" x2="{x + 5:.1f}" y2="{y1:.1f}" stroke="{color}" stroke-width="1"/>')
    lines.append(f'  <line x1="{x - 5:.1f}" y1="{y2:.1f}" x2="{x + 5:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="1"/>')
    my = (y1 + y2) / 2.0
    lines.append(f'  <text x="{x + 6:.1f}" y="{my + 3:.1f}" fill="{color}" font-family="monospace" font-size="9.5">{_esc(label)}</text>')


def render_dwg_bm_01_plans(bundle: dict[str, Any]) -> str:
    """DWG-BM-01: Comparative Dimensioned Multi-Scale Bunker Plans (12 / 100 / 600 m^2 1L & 2L)."""
    w, h = 1120, 640
    lines = _svg_open(w, h, "DWG-BM-01", "MULTI-SCALE BUNKER DIMENSIONED PLANS (MINI 12 / MEDIUM 100 / MANSION 600 m2)")
    scales = bundle["bunkerScales"]

    # Panel boxes (2x2 grid)
    panels = [
        ("MINI_12M2", 20, 64, 530, 260, "A. MINI_12M2 (NON-HABITABLE UTILITY, BUNKER-01 REF)"),
        ("MEDIUM_100M2", 570, 64, 530, 260, "B. MEDIUM_100M2 (CODE-GATED HABITABLE STUDY)"),
        ("MANSION_600M2_1L", 20, 336, 530, 260, "C. MANSION_600M2_1L (2.0 m GALLERY + SPINE + DUAL EGRESS)"),
        ("MANSION_600M2_2L", 570, 336, 530, 260, "D. MANSION_600M2_2L (2 LEVELS x 300 m2 + LIFT & 2 STAIRS)"),
    ]
    for sid, px, py, pw, ph, ptitle in panels:
        lines.append(f'  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
        lines.append(f'  <text x="{px + 12}" y="{py + 20}" fill="#e2e8f0" font-family="monospace" font-size="11" font-weight="bold">{_esc(ptitle)}</text>')
        sc = scales.get(sid)
        if sc is None:
            continue
        g = sc["geometry"]
        s = sc["structuralAndEnvelopeQuantities"]
        pad_l = float(g["padOuterLength_m"])
        pad_w = float(g["padOuterWidth_m"])
        ext_l = float(g["externalLength_m"])
        ext_w = float(g["externalWidth_m"])
        int_l = float(g["internalLength_m"])
        int_w = float(g["internalWidth_m"])
        gal_w = float(g["outerDrainageGalleryWidth_m"])

        # Fit plan inside left 300x170 region of panel
        avail_w, avail_h = 260.0, 155.0
        scale = min(avail_w / pad_l, avail_h / pad_w)
        cx = px + 165.0
        cy = py + 138.0

        # Outer drainage gallery pad (if present)
        if gal_w > 0.0:
            gw, gh = pad_l * scale, pad_w * scale
            lines.append(f'  <rect x="{cx - gw / 2:.1f}" y="{cy - gh / 2:.1f}" width="{gw:.1f}" height="{gh:.1f}" fill="#1e293b" stroke="#64748b" stroke-width="1.2" stroke-dasharray="4,2"/>')
        # Structural concrete shell
        ew, eh = ext_l * scale, ext_w * scale
        iw, ih = int_l * scale, int_w * scale
        lines.append(f'  <rect x="{cx - ew / 2:.1f}" y="{cy - eh / 2:.1f}" width="{ew:.1f}" height="{eh:.1f}" fill="#475569" stroke="#cbd5e1" stroke-width="1.5"/>')
        lines.append(f'  <rect x="{cx - iw / 2:.1f}" y="{cy - ih / 2:.1f}" width="{iw:.1f}" height="{ih:.1f}" fill="#0f172a" stroke="#94a3b8" stroke-width="1"/>')

        # Internal 2.70x1.50 m service spine (medium & mansion)
        if g["hasInternalServiceSpine"]:
            sp_w = max(8.0, (int_l - 2.4) * scale)
            sp_h = max(7.0, 1.50 * scale)
            lines.append(f'  <rect x="{cx - sp_w / 2:.1f}" y="{cy - sp_h / 2:.1f}" width="{sp_w:.1f}" height="{sp_h:.1f}" fill="#0e7490" stroke="#38bdf8" stroke-width="1"/>')
            lines.append(f'  <text x="{cx:.1f}" y="{cy + 3:.1f}" text-anchor="middle" fill="#e0f2fe" font-family="monospace" font-size="8">1.5m SPINE</text>')

        # Lift shaft on 2-level mansion
        if g["levels"] > 1:
            lw = max(12.0, 2.2 * scale)
            lines.append(f'  <rect x="{cx - lw / 2:.1f}" y="{cy - lw / 2:.1f}" width="{lw:.1f}" height="{lw:.1f}" fill="#1d4ed8" stroke="#93c5fd" stroke-width="1"/>')

        # Primary hatch (NW) & Remote Secondary Egress (SE >= D/2)
        hx = max(10.0, 1.4 * scale)
        lines.append(f'  <rect x="{cx - iw / 2 + 4:.1f}" y="{cy - ih / 2 + 4:.1f}" width="{hx:.1f}" height="{hx:.1f}" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
        if sc["habitableCodeGateStudy"]["applicable"]:
            lines.append(f'  <rect x="{cx + iw / 2 - hx - 4:.1f}" y="{cy + ih / 2 - hx - 4:.1f}" width="{hx:.1f}" height="{hx:.1f}" fill="#ef4444" stroke="#fee2e2" stroke-width="1"/>')
            # Diagonal D/2 line
            lines.append(f'  <line x1="{cx - iw / 2 + 4 + hx / 2:.1f}" y1="{cy - ih / 2 + 4 + hx / 2:.1f}" x2="{cx + iw / 2 - hx / 2 - 4:.1f}" y2="{cy + ih / 2 - hx / 2 - 4:.1f}" stroke="#fca5a5" stroke-width="0.8" stroke-dasharray="3,3"/>')

        _dim_h(lines, cx - ew / 2, cx + ew / 2, cy - eh / 2 - 14, f"{ext_l:.2f}m ext ({int_l:.1f}m int)")
        _dim_v(lines, cx + max(ew, pad_l * scale) / 2 + 6, cy - eh / 2, cy + eh / 2, f"{ext_w:.1f}m")

        # Right-hand specs block
        rx = px + 345
        specs = [
            f"Area: {g['internalFloorArea_m2']:.0f} m2 ({g['levels']}L)",
            f"Cut Depth: {g['excavationDepth_m']:.2f} m",
            f"Cover: {g['soilCover_m']:.2f} m",
            f"Concrete: {s['concreteGrossWithWaste_m3']:.1f} m3",
            f"Rebar: {s['rebarConventional_t']:.2f} t",
            f"HDPE: {s['waterproofingGrossWithWaste_m2']:.0f} m2",
            f"Anchors: {s['helicalUpliftAnchorCount']}x (125kN)",
            f"Gallery: {gal_w:.1f} m",
            f"Egress: {'2x Remote' if sc['habitableCodeGateStudy']['applicable'] else '1x Util Hatch'}",
            f"SWPPP >=1ac: {'YES' if g['triggersSwpppOneAcre'] else 'NO'}",
        ]
        for idx, line in enumerate(specs):
            lines.append(f'  <text x="{rx}" y="{py + 46 + idx * 19}" fill="#cbd5e1" font-family="monospace" font-size="9.5">{_esc(line)}</text>')

    return _svg_close(
        lines, w, h,
        "Legend: Orange=Primary Hatch | Red=Remote 2nd Egress (>=D/2) | Cyan=2.70x1.50m Spine | Dashed=2.0m Outer Drainage Gallery | All CO/AHJ Gates UNRESOLVED",
    )


def render_dwg_bm_02_sections(bundle: dict[str, Any]) -> str:
    """DWG-BM-02: Vertical Cross-Sections, Benched vs Shored Cut, Waterproofing Layers & Excavator Reach Overlay."""
    w, h = 1120, 620
    lines = _svg_open(w, h, "DWG-BM-02", "CROSS-SECTION, EXCAVATION BENCHING/SHORING, WATERPROOFING LAYERS & EXCAVATOR REACH OVERLAY")

    # Left panel: Medium/Mansion cut-and-cover section with 1:1 benched slope (left) vs secant shoring (right)
    lines.append('  <rect x="20" y="64" width="690" height="512" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="34" y="84" fill="#e2e8f0" font-family="monospace" font-size="11" font-weight="bold">VERTICAL SECTION: LEFT = 1:1 BENCHED SLOPE | RIGHT = SHORED VERTICAL WALL + 2.0m GALLERY</text>')

    gy = 180.0  # Ground line y
    # Original grade & earth fill
    lines.append(f'  <line x1="36" y1="{gy:.1f}" x2="694" y2="{gy:.1f}" stroke="#22c55e" stroke-width="2"/>')
    lines.append(f'  <text x="116" y="{gy - 6:.1f}" fill="#86efac" font-family="monospace" font-size="9.5">EXISTING GRADE (EL 0.00 m)</text>')

    # Pit excavation polygon (left 1:1 benched slope, right vertical shored wall)
    pit_bot_y = 445.0
    lines.append(f'  <polygon points="75,{gy:.1f} 190,{pit_bot_y:.1f} 590,{pit_bot_y:.1f} 590,{gy:.1f}" fill="#1c1917" stroke="#a8a29e" stroke-width="1.2" stroke-dasharray="5,3"/>')
    # Right vertical shored soldier-pile wall
    lines.append(f'  <rect x="590" y="{gy - 10:.1f}" width="16" height="{pit_bot_y - gy + 45:.1f}" fill="#64748b" stroke="#cbd5e1" stroke-width="1"/>')
    lines.append('  <text x="612" y="210" fill="#cbd5e1" font-family="monospace" font-size="9">SHORING WALL</text>')
    lines.append('  <text x="612" y="224" fill="#94a3b8" font-family="monospace" font-size="8.5">(PE-designed</text>')
    lines.append('  <text x="612" y="236" fill="#94a3b8" font-family="monospace" font-size="8.5">OSHA Sub. P)</text>')

    # Crushed #57 drainage bed + geotextile
    lines.append(f'  <rect x="195" y="{pit_bot_y - 22:.1f}" width="390" height="22" fill="#334155" stroke="#94a3b8" stroke-width="1"/>')
    lines.append('  <text x="390" y="438" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="8.5">#57 CRUSHED STONE DRAINAGE BED + 270 g/m2 GEOTEXTILE + FRENCH DRAIN</text>')

    # Helical uplift anchors below slab (reconciled 125.12 kN allow each)
    for ax in (235, 315, 395, 475, 545):
        lines.append(f'  <line x1="{ax}" y1="{pit_bot_y:.1f}" x2="{ax}" y2="{pit_bot_y + 72:.1f}" stroke="#f59e0b" stroke-width="2.5"/>')
        for hy in (pit_bot_y + 35, pit_bot_y + 58):
            lines.append(f'  <line x1="{ax - 12}" y1="{hy:.1f}" x2="{ax + 12}" y2="{hy:.1f}" stroke="#fbbf24" stroke-width="2"/>')
    lines.append(f'  <text x="390" y="{pit_bot_y + 92:.1f}" text-anchor="middle" fill="#fbbf24" font-family="monospace" font-size="9.5">HELICAL UPLIFT ANCHORS (125.12 kN ALLOW / 250.24 kN ULT EACH; 144x ON V3 600 m2)</text>')

    # Concrete mat + walls + roof + 2.0 m outer drainage gallery
    lines.append('  <rect x="210" y="255" width="355" height="168" fill="#475569" stroke="#e2e8f0" stroke-width="1.8"/>')
    # Dual HDPE waterproofing wrap (green border)
    lines.append('  <rect x="206" y="251" width="363" height="174" fill="none" stroke="#22c55e" stroke-width="2.2"/>')
    # Interior bunker cavity + service spine
    lines.append('  <rect x="232" y="278" width="248" height="122" fill="#0f172a" stroke="#94a3b8" stroke-width="1"/>')
    lines.append('  <rect x="325" y="294" width="54" height="106" fill="#0e7490" stroke="#38bdf8" stroke-width="1"/>')
    lines.append('  <text x="352" y="348" text-anchor="middle" fill="#e0f2fe" font-family="monospace" font-size="8">SPINE</text>')
    # Outer 2.0 m inspectable drainage gallery on right
    lines.append('  <rect x="498" y="292" width="54" height="108" fill="#1e293b" stroke="#38bdf8" stroke-width="1"/>')
    lines.append('  <text x="525" y="344" text-anchor="middle" fill="#7dd3fc" font-family="monospace" font-size="8">2.0m</text>')
    lines.append('  <text x="525" y="356" text-anchor="middle" fill="#7dd3fc" font-family="monospace" font-size="8">GAL.</text>')
    # Earth cover over roof (0.50-1.20 m) + XPS rigid insulation
    lines.append('  <rect x="206" y="242" width="363" height="9" fill="#f472b6"/>')
    lines.append('  <rect x="195" y="180" width="390" height="62" fill="#3f2e21" fill-opacity="0.7" stroke="#92400e" stroke-width="1"/>')
    lines.append('  <text x="390" y="216" text-anchor="middle" fill="#fde68a" font-family="monospace" font-size="9.5">COMPACTED EARTH COVER (0.50-1.20 m) + 100 mm XPS INSULATION + DUAL HDPE</text>')

    # Excavator reach overlay sitting on grade left of pit
    lines.append('  <rect x="40" y="142" width="66" height="38" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
    lines.append('  <text x="73" y="164" text-anchor="middle" fill="#0c1219" font-family="monospace" font-size="8" font-weight="bold">EXC-DEEP</text>')
    # Reach arcs: OCE-EXC-01 (2.5 m shortfall, red dashed) vs OCE-EXC-DEEP-01 (4.85 m depth, cyan solid)
    lines.append('  <path d="M 96 178 A 110 110 0 0 1 190 290" fill="none" stroke="#ef4444" stroke-width="1.8" stroke-dasharray="4,3"/>')
    lines.append('  <text x="148" y="246" fill="#fca5a5" font-family="monospace" font-size="8.5">EXC-01: 2.50m FAIL</text>')
    lines.append('  <path d="M 96 178 A 235 235 0 0 1 268 420" fill="none" stroke="#38bdf8" stroke-width="2"/>')
    lines.append('  <text x="115" y="388" fill="#7dd3fc" font-family="monospace" font-size="8.5">EXC-DEEP-01: 4.85m / 7.20m REACH</text>')

    _dim_v(lines, 616, gy, pit_bot_y, "3.65-8.90m CUT")

    # Right panel: Layer stackup & equipment reach gap-closure scorecard
    lines.append('  <rect x="726" y="64" width="374" height="512" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="740" y="84" fill="#38bdf8" font-family="monospace" font-size="11" font-weight="bold">ENVELOPE LAYER STACK &amp; REACH CLOSURE</text>')
    layers = [
        ("1. Vegetated Topsoil / Cover", "0.50 - 1.20 m compacted fill", "#86efac"),
        ("2. Protection Geotextile", "270 g/m2 (8 oz) non-woven fleece", "#cbd5e1"),
        ("3. Below-Grade Rigid XPS", "100 mm (275 kPa) R-20 board", "#f472b6"),
        ("4. Dual 2.0 mm HDPE Wrap", "Thermal-welded + PVC waterstops", "#22c55e"),
        ("5. Structural RC / Vault", "0.25 - 0.50 m walls/roof + rebar/PT", "#e2e8f0"),
        ("6. Outer Drainage Gallery", "2.0 m inspectable perimeter (600m2)", "#38bdf8"),
        ("7. Under-Slab Drainage Bed", "0.20 - 0.40 m washed #57 stone", "#94a3b8"),
        ("8. Helical Uplift Anchors", "125.12 kN allow (FS=2.0 Hoyt-Clem.)", "#fbbf24"),
    ]
    for idx, (lname, lspec, lcol) in enumerate(layers):
        yy = 108 + idx * 36
        lines.append(f'  <rect x="740" y="{yy}" width="12" height="22" fill="{lcol}"/>')
        lines.append(f'  <text x="760" y="{yy + 10}" fill="#f1f5f9" font-family="monospace" font-size="9.5" font-weight="bold">{_esc(lname)}</text>')
        lines.append(f'  <text x="760" y="{yy + 22}" fill="#94a3b8" font-family="monospace" font-size="9">{_esc(lspec)}</text>')

    lines.append('  <line x1="740" y1="406" x2="1086" y2="406" stroke="#334155" stroke-width="1"/>')
    lines.append('  <text x="740" y="426" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">EXCAVATOR GAP-CLOSURE SCORECARD</text>')
    cards = [
        "OCE-EXC-01 (legacy):  2.50 m depth (-1.15 m SHORT)",
        "                      23.04 kWh usable (-56.96 kWh)",
        "OCE-EXC-DEEP-01:      4.85 m depth (+1.20 m MARGIN)",
        "                      7.20 m reach / 4.60 m dump",
        "                      120 kWh LFP -> 91.8 kWh usable",
        "                      (+11.8 kWh over 80 kWh BW-008)",
        "M-EARTH vs EXC-01:    M-EARTH=pad/piles; DEEP=pits",
    ]
    for idx, txt in enumerate(cards):
        col = "#fca5a5" if "SHORT" in txt or "-56.96" in txt else "#86efac"
        lines.append(f'  <text x="740" y="{446 + idx * 18}" fill="{col}" font-family="monospace" font-size="9.2">{_esc(txt)}</text>')

    return _svg_close(
        lines, w, h,
        "Benched 1:1 slopes require wider land disturbance (SWPPP >= 4,047 m2); shored cuts minimize spoil volume. All shoring requires PE stamp.",
    )


def render_dwg_bm_03_earthmoving(bundle: dict[str, Any]) -> str:
    """DWG-BM-03: Dimensioned Orthographic Blueprints of Bunker Earthmoving Fleet."""
    w, h = 1120, 600
    lines = _svg_open(w, h, "DWG-BM-03", "BUNKER EARTHMOVING FLEET DIMENSIONED ORTHOGRAPHIC PROFILES (SI METRES)")

    cards = [
        ("OCE-EXC-DEEP-01 (10 t Deep-Reach Excavator + Breaker)", 20, 64, 530, 244, "6.22m L x 2.30m W x 2.75m H | 4.85m dig | 120 kWh LFP (91.8 kWh usable)"),
        ("OCE-HAUL-01:APP-HAUL-SPOIL-SPEC (Articulated Hauler)", 570, 64, 530, 244, "3.10m L x 1.55m W x 1.65m H | 3,000 kg skip | 60 kWh LFP dual-pack"),
        ("OCE-COMP-01:APP-COMP-BACKFILL-SPEC (Backfill Roller)", 20, 320, 530, 244, "2.10m L x 1.15m W x 1.35m H | 1.0 m drum | 30 kWh LFP + edge inhibit"),
        ("OCE-CTL-01 / ACMS-V2-M-EARTH (Pad & Helical-Pile Role)", 570, 320, 530, 244, "3.40m L x 1.50-1.80m W x 1.95-2.20m H | 30-45 kWh | 16 kNm pile driver"),
    ]
    for title, px, py, pw, ph, sub in cards:
        lines.append(f'  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
        lines.append(f'  <text x="{px + 12}" y="{py + 20}" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">{_esc(title)}</text>')
        lines.append(f'  <text x="{px + 12}" y="{py + 36}" fill="#94a3b8" font-family="monospace" font-size="9">{_esc(sub)}</text>')
        gy = py + 208
        lines.append(f'  <line x1="{px + 20}" y1="{gy}" x2="{px + pw - 20}" y2="{gy}" stroke="#475569" stroke-width="1.2"/>')

    # Draw crisp side-elevation silhouettes inside each card
    # 1. OCE-EXC-DEEP-01 (card 0, ground y=272)
    lines.append('  <rect x="75" y="236" width="150" height="36" rx="14" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append('  <rect x="115" y="220" width="70" height="16" fill="#64748b"/>')
    lines.append('  <rect x="65" y="198" width="170" height="22" fill="#334155" stroke="#cbd5e1" stroke-width="1"/>')
    lines.append('  <rect x="68" y="148" width="76" height="50" fill="#16a34a" stroke="#86efac" stroke-width="1"/>')
    lines.append('  <text x="106" y="177" text-anchor="middle" fill="#052e16" font-family="monospace" font-size="8.5" font-weight="bold">120kWh</text>')
    lines.append('  <rect x="148" y="132" width="72" height="66" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
    lines.append('  <rect x="225" y="168" width="22" height="30" fill="#d97706"/>')
    lines.append('  <polygon points="242,175 335,126 420,152 436,244 416,244 402,168 332,146 248,192" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
    lines.append('  <polygon points="416,242 468,242 458,272 412,272" fill="#475569" stroke="#e2e8f0" stroke-width="1"/>')
    _dim_h(lines, 65, 468, 290, "6.22 m Stowed (7.20 m Reach / 4.85 m Dig Depth)")
    _dim_v(lines, 480, 132, 272, "2.75 m")

    # 2. OCE-HAUL-01 (card 1, ground y=272)
    lines.append('  <rect x="635" y="236" width="175" height="36" rx="14" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append('  <rect x="645" y="212" width="160" height="24" fill="#475569"/>')
    lines.append('  <polygon points="650,212 758,212 775,152 632,152" fill="#f59e0b" stroke="#fef3c7" stroke-width="1.2"/>')
    lines.append('  <text x="704" y="186" text-anchor="middle" fill="#0c1219" font-family="monospace" font-size="9" font-weight="bold">3,000 kg SKIP</text>')
    lines.append('  <rect x="765" y="166" width="52" height="46" fill="#16a34a" stroke="#86efac" stroke-width="1"/>')
    lines.append('  <text x="791" y="192" text-anchor="middle" fill="#052e16" font-family="monospace" font-size="8">60kWh</text>')
    _dim_h(lines, 632, 817, 290, "3.10 m Length (15% Grade SAHR Brakes)")
    _dim_v(lines, 840, 152, 272, "1.65 m")

    # 3. OCE-COMP-01 (card 2, ground y=528)
    lines.append('  <circle cx="148" cy="488" r="40" fill="#64748b" stroke="#e2e8f0" stroke-width="2"/>')
    lines.append('  <circle cx="148" cy="488" r="14" fill="#f59e0b"/>')
    lines.append('  <circle cx="295" cy="494" r="34" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    lines.append('  <rect x="148" y="458" width="150" height="26" fill="#475569"/>')
    lines.append('  <rect x="215" y="420" width="88" height="38" fill="#16a34a" stroke="#86efac" stroke-width="1"/>')
    lines.append('  <text x="259" y="443" text-anchor="middle" fill="#052e16" font-family="monospace" font-size="8">30kWh</text>')
    lines.append('  <rect x="260" y="388" width="14" height="32" fill="#dc2626"/>')
    _dim_h(lines, 108, 329, 546, "2.10 m Length (1.0 m Vibratory Drum + CMV)")
    _dim_v(lines, 355, 388, 528, "1.35 m")

    # 4. OCE-CTL-01 / M-EARTH (card 3, ground y=528)
    lines.append('  <rect x="650" y="492" width="155" height="36" rx="14" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5"/>')
    lines.append('  <rect x="640" y="454" width="165" height="38" fill="#475569" stroke="#cbd5e1" stroke-width="1"/>')
    lines.append('  <rect x="652" y="410" width="76" height="44" fill="#16a34a" stroke="#86efac" stroke-width="1"/>')
    lines.append('  <text x="690" y="436" text-anchor="middle" fill="#052e16" font-family="monospace" font-size="8">30-45kWh</text>')
    lines.append('  <polygon points="728,430 850,456 850,474 728,448" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
    lines.append('  <rect x="850" y="432" width="24" height="96" fill="#0284c7" stroke="#bae6fd" stroke-width="1"/>')
    lines.append('  <text x="892" y="484" fill="#7dd3fc" font-family="monospace" font-size="8.5">16 kNm HELICAL</text>')
    lines.append('  <text x="892" y="496" fill="#7dd3fc" font-family="monospace" font-size="8.5">PILE AUGER</text>')
    _dim_h(lines, 640, 874, 546, "3.40 m Length (Role: Pad Prep & Helical Anchors)")
    _dim_v(lines, 970, 410, 528, "2.20 m")

    return _svg_close(
        lines, w, h,
        "Catalog CAD: hardware/oce-exc-deep01/cad/, hardware/ctl01/cad/, hardware/acms-v2-m-earth/cad/ | All machines R0 concept only.",
    )


def render_dwg_bm_04_quarry(bundle: dict[str, Any]) -> str:
    """DWG-BM-04: Surface Quarry & Spoil Processing Fleet Orthographics + Pit-to-Stockpile Flowsheet."""
    w, h = 1120, 600
    lines = _svg_open(w, h, "DWG-BM-04", "SURFACE QUARRY & AGGREGATE/SPOIL PROCESSING FLOWSHEET & ORTHOGRAPHIC BLUEPRINTS")

    flow = bundle["equipmentAndMaintenance"]["surfaceQuarryFlowsheet"]
    # Top band: Pit-to-Stockpile process flow boxes
    lines.append('  <rect x="20" y="64" width="1080" height="236" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="34" y="84" fill="#38bdf8" font-family="monospace" font-size="11" font-weight="bold">PIT-TO-STOCKPILE MODULAR ELECTRIC AGGREGATE &amp; SPOIL PROCESSING TRAIN (ALL UNITS &lt;= 2.40 m TRANSPORT WIDTH)</text>')

    stations = [
        ("1. DRILL / SPLIT", "OCE-QUARRY-DRILL-01", "38 t/h | 20 kW", "6m holes + 350t", "non-explosive", "#f59e0b"),
        ("2. LOAD / BREAK", "OCE-EXC-DEEP-01", "65 t/h | 30 kW", "0.45m3 bucket /", "1,200 J breaker", "#eab308"),
        ("3. PRIMARY JAW", "OCE-CRUSH-JAW-01", "45 t/h | 56 kW", "600x400 mm jaw", "<=350 -> 60mm", "#d97706"),
        ("4. CONE / VSI", "OCE-CRUSH-SEC-01", "35 t/h | 55 kW", "ASTM #57 stone", "& mfg sand", "#ea580c"),
        ("5. SCREEN/WASH", "OCE-SCREEN-WASH-01", "60/30 t/h | 30kW", "3-deck + 85% H2O", "closed recycle", "#0284c7"),
        ("6. STACKER", "OCE-STACK-CONV-01", "120 t/h | 11 kW", "15m radial boom", "450 m3 piles", "#16a34a"),
    ]
    for idx, (st, eid, rate, l1, l2, col) in enumerate(stations):
        bx = 34 + idx * 176
        by = 104
        lines.append(f'  <rect x="{bx}" y="{by}" width="156" height="126" rx="4" fill="#162231" stroke="{col}" stroke-width="1.6"/>')
        lines.append(f'  <rect x="{bx}" y="{by}" width="156" height="22" fill="{col}"/>')
        lines.append(f'  <text x="{bx + 78}" y="{by + 15}" text-anchor="middle" fill="#0c1219" font-family="monospace" font-size="9.5" font-weight="bold">{_esc(st)}</text>')
        lines.append(f'  <text x="{bx + 78}" y="{by + 40}" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="8.5" font-weight="bold">{_esc(eid)}</text>')
        lines.append(f'  <text x="{bx + 78}" y="{by + 60}" text-anchor="middle" fill="#7dd3fc" font-family="monospace" font-size="9">{_esc(rate)}</text>')
        lines.append(f'  <text x="{bx + 78}" y="{by + 82}" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="8.5">{_esc(l1)}</text>')
        lines.append(f'  <text x="{bx + 78}" y="{by + 98}" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="8.5">{_esc(l2)}</text>')
        if idx < len(stations) - 1:
            ax1 = bx + 156
            ax2 = bx + 176
            lines.append(f'  <line x1="{ax1}" y1="{by + 63}" x2="{ax2 - 4}" y2="{by + 63}" stroke="#38bdf8" stroke-width="2"/>')
            lines.append(f'  <polygon points="{ax2 - 6},{by + 58} {ax2},{by + 63} {ax2 - 6},{by + 68}" fill="#38bdf8"/>')

    # Closed-circuit return arrow from Stage 5 overs back to Stage 4 VSI/Cone
    lines.append('  <path d="M 816 230 L 816 254 L 640 254 L 640 232" fill="none" stroke="#f97316" stroke-width="1.5" stroke-dasharray="4,2"/>')
    lines.append('  <text x="728" y="268" text-anchor="middle" fill="#fdba74" font-family="monospace" font-size="9">OVERSIZE CLOSED-CIRCUIT RETURN (>20 mm -> SECONDARY CONE/VSI)</text>')
    lines.append(
        f'  <text x="34" y="288" fill="#86efac" font-family="monospace" font-size="9.5">'
        f'Crushed Bottleneck: {flow["bottleneckThroughputCrushed_t_per_h"]:.0f} t/h | Alluvial Dry Screen: {flow["bottleneckThroughputAlluvialScreenOnly_t_per_h"]:.0f} t/h | '
        f'Connected Power: {flow["totalConnectedElectricalPower_kW"]:.0f} kW | Water Recycle: {flow["closedLoopWaterRecycleFraction"] * 100:.0f}% | OSHA 1926.1153 Wet Dust Control</text>'
    )

    # Bottom band: Orthographic elevations of Jaw Crusher + Screener/Washer + 4 Stockpile Fractions
    lines.append('  <rect x="20" y="314" width="1080" height="244" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="34" y="334" fill="#e2e8f0" font-family="monospace" font-size="11" font-weight="bold">ORTHOGRAPHIC SILHOUETTES: PRIMARY JAW CRUSHER (6.2 m) + 3-DECK SCREENER/WASHER (5.6 m) + 4 STOCKPILE FRACTIONS</text>')

    gy = 516
    lines.append(f'  <line x1="34" y1="{gy}" x2="1086" y2="{gy}" stroke="#475569" stroke-width="1.2"/>')
    # Jaw crusher silhouette
    lines.append('  <rect x="64" y="484" width="184" height="32" rx="12" fill="#1e293b" stroke="#94a3b8" stroke-width="1.2"/>')
    lines.append('  <rect x="52" y="464" width="210" height="20" fill="#475569"/>')
    lines.append('  <polygon points="52,464 116,464 108,386 44,386" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
    lines.append('  <rect x="116" y="394" width="68" height="70" fill="#d97706" stroke="#fde68a" stroke-width="1"/>')
    lines.append('  <circle cx="150" cy="430" r="24" fill="#64748b" stroke="#e2e8f0" stroke-width="1.5"/>')
    lines.append('  <rect x="184" y="416" width="66" height="48" fill="#16a34a"/>')
    lines.append('  <polygon points="246,448 318,418 324,432 252,462" fill="#334155" stroke="#cbd5e1" stroke-width="1"/>')
    _dim_h(lines, 52, 324, 536, "OCE-CRUSH-JAW-01 (6.20 m L x 2.40 m W | <=18 t)")

    # Screener/Washer silhouette
    lines.append('  <rect x="380" y="486" width="168" height="30" rx="12" fill="#1e293b" stroke="#94a3b8" stroke-width="1.2"/>')
    lines.append('  <rect x="366" y="466" width="204" height="20" fill="#475569"/>')
    lines.append('  <rect x="368" y="392" width="56" height="74" fill="#f59e0b"/>')
    lines.append('  <rect x="424" y="446" width="90" height="20" fill="#0369a1"/>')
    lines.append('  <rect x="424" y="390" width="90" height="56" fill="#0ea5e9" stroke="#bae6fd" stroke-width="1"/>')
    lines.append('  <rect x="514" y="412" width="56" height="54" fill="#16a34a"/>')
    _dim_h(lines, 366, 570, 536, "OCE-SCREEN-WASH-01 (5.60 m L x 2.40 m W)")

    # 4 Conical Stockpile Outputs
    piles = [
        (670, "#22c55e", "1. TOPSOIL", "0-12 mm"),
        (780, "#eab308", "2. WASH SAND", "0-4.75 mm"),
        (890, "#38bdf8", "3. #57 STONE", "6-19 mm"),
        (1000, "#94a3b8", "4. ARMOR/BASE", "40-350 mm"),
    ]
    for cx, col, p1, p2 in piles:
        lines.append(f'  <polygon points="{cx - 44},{gy} {cx},{gy - 78} {cx + 44},{gy}" fill="{col}" fill-opacity="0.35" stroke="{col}" stroke-width="1.5"/>')
        lines.append(f'  <text x="{cx}" y="{gy - 84}" text-anchor="middle" fill="{col}" font-family="monospace" font-size="9" font-weight="bold">{_esc(p1)}</text>')
        lines.append(f'  <text x="{cx}" y="{gy + 16}" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="8.5">{_esc(p2)}</text>')

    return _svg_close(
        lines, w, h,
        "Catalog CAD: hardware/oce-quarry-plant01/cad/oce_quarry_plant01_concept.scad | Surface mining & silica permits required before operation.",
    )


def render_dwg_bm_05_underground(bundle: dict[str, Any]) -> str:
    """DWG-BM-05: Compact Underground Hard-Rock Adit Section & Low-Profile Jumbo / LHD Blueprints."""
    w, h = 1120, 600
    lines = _svg_open(w, h, "DWG-BM-05", "COMPACT UNDERGROUND HARD-ROCK MINING SUITE & 3.5 x 3.5 m ADIT GROUND-SUPPORT BLUEPRINT")
    uc = bundle["equipmentAndMaintenance"]["undergroundMiningCycle"]

    # Left panel: 3.5 x 3.5 m horseshoe adit cross-section with rock bolts, shotcrete, 600 mm vent duct & LHD envelope
    lines.append('  <rect x="20" y="64" width="440" height="492" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="34" y="84" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">ADIT SECTION (3.5 x 3.5 m) + SUPPORT + CLEARANCE</text>')

    # Bedrock host + shotcrete lining + arch rock bolts
    lines.append('  <rect x="52" y="102" width="376" height="360" fill="#1c1917" stroke="#57534e" stroke-width="1"/>')
    # Excavated horseshoe opening centered at x=240, floor y=430
    lines.append('  <path d="M 118 430 L 118 286 A 122 122 0 0 1 362 286 L 362 430 Z" fill="#0f172a" stroke="#f59e0b" stroke-width="6"/>')
    lines.append('  <text x="240" y="150" text-anchor="middle" fill="#fde68a" font-family="monospace" font-size="9">75 mm FIBER SHOTCRETE + #6 MESH</text>')
    # Radial 2.4 m rock bolts in crown (1.2 x 1.2 m pattern)
    bolt_coords = [
        (134, 240, 86, 212),
        (170, 190, 134, 146),
        (240, 164, 240, 112),
        (310, 190, 346, 146),
        (346, 240, 394, 212),
    ]
    for x1, y1, x2, y2 in bolt_coords:
        lines.append(f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#ef4444" stroke-width="2.5"/>')
    # 600 mm auxiliary mine ventilation duct hanging top-right
    lines.append('  <circle cx="318" cy="242" r="24" fill="#0284c7" stroke="#bae6fd" stroke-width="1.5"/>')
    lines.append('  <text x="318" y="245" text-anchor="middle" fill="#f0f9ff" font-family="monospace" font-size="8">600mm</text>')
    lines.append('  <text x="318" y="276" text-anchor="middle" fill="#7dd3fc" font-family="monospace" font-size="8">12 m3/s VENT</text>')
    # Low-profile OCE-MINE-LHD-01 (1.75 m W x 1.85 m H -> 122x129 px inside 244 px wide opening)
    lines.append('  <rect x="179" y="301" width="122" height="129" fill="#16a34a" fill-opacity="0.35" stroke="#22c55e" stroke-width="1.8"/>')
    lines.append('  <text x="240" y="362" text-anchor="middle" fill="#dcfce7" font-family="monospace" font-size="9" font-weight="bold">LHD 1.75x1.85m</text>')
    lines.append('  <text x="240" y="378" text-anchor="middle" fill="#86efac" font-family="monospace" font-size="8.5">(0.87m/side clear)</text>')
    _dim_h(lines, 118, 362, 480, "3.50 m Clear Heading Width (2.0 m Jumbo fits)")
    lines.append('  <text x="34" y="512" fill="#fca5a5" font-family="monospace" font-size="9">GAS SENSORS: O2, CO, NO2, CH4, H2S, Radon (Continuous)</text>')
    lines.append('  <text x="34" y="530" fill="#94a3b8" font-family="monospace" font-size="8.5">MSHA 30 CFR Part 57 + PE Ground-Control Plan Required</text>')

    # Right panels: Side elevations of OCE-MINE-JUMBO-01 (top) and OCE-MINE-LHD-01 (bottom)
    lines.append('  <rect x="476" y="64" width="624" height="238" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="490" y="84" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">OCE-MINE-JUMBO-01: BATTERY-ELECTRIC DRILL, BOLTER &amp; SHOTCRETE CARRIER (6.40 x 2.00 x 2.20 m)</text>')
    gy1 = 258
    lines.append(f'  <line x1="490" y1="{gy1}" x2="1084" y2="{gy1}" stroke="#475569" stroke-width="1.2"/>')
    lines.append('  <circle cx="566" cy="234" r="24" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    lines.append('  <circle cx="718" cy="234" r="24" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    lines.append('  <rect x="520" y="210" width="246" height="26" fill="#475569"/>')
    lines.append('  <rect x="520" y="162" width="90" height="48" fill="#16a34a" stroke="#86efac" stroke-width="1"/>')
    lines.append('  <text x="565" y="190" text-anchor="middle" fill="#052e16" font-family="monospace" font-size="8.5">90kWh</text>')
    lines.append('  <rect x="528" y="132" width="76" height="26" rx="10" fill="#0ea5e9"/>')
    lines.append('  <rect x="612" y="130" width="100" height="80" fill="#f59e0b" stroke="#fef3c7" stroke-width="1"/>')
    lines.append('  <text x="662" y="174" text-anchor="middle" fill="#0c1219" font-family="monospace" font-size="8.5" font-weight="bold">FOPS</text>')
    lines.append('  <rect x="714" y="166" width="52" height="44" fill="#0284c7"/>')
    lines.append('  <rect x="766" y="182" width="84" height="20" fill="#d97706"/>')
    lines.append('  <rect x="766" y="154" width="218" height="26" fill="#dc2626" stroke="#fee2e2" stroke-width="1"/>')
    lines.append('  <text x="875" y="171" text-anchor="middle" fill="#fff1f2" font-family="monospace" font-size="8.5">3.2 m FEED BEAM / BOLTER</text>')
    _dim_h(lines, 520, 984, 278, "6.40 m Stowed Length (3.0 m Pull/Round | Zero Diesel Exhaust)")
    _dim_v(lines, 1004, 130, 258, "2.20 m")

    lines.append('  <rect x="476" y="316" width="624" height="240" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="490" y="336" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">OCE-MINE-LHD-01: LOW-PROFILE 3.5 t / 1.6 m3 ELECTRIC LHD LOADER (5.30 x 1.75 x 1.85 m)</text>')
    gy2 = 498
    lines.append(f'  <line x1="490" y1="{gy2}" x2="1084" y2="{gy2}" stroke="#475569" stroke-width="1.2"/>')
    lines.append('  <circle cx="585" cy="472" r="26" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    lines.append('  <circle cx="725" cy="472" r="26" fill="#1e293b" stroke="#94a3b8" stroke-width="2"/>')
    lines.append('  <rect x="515" y="446" width="265" height="28" fill="#475569"/>')
    lines.append('  <rect x="515" y="392" width="112" height="54" fill="#16a34a" stroke="#86efac" stroke-width="1"/>')
    lines.append('  <text x="571" y="423" text-anchor="middle" fill="#052e16" font-family="monospace" font-size="8.5">90kWh SWAP</text>')
    lines.append('  <rect x="630" y="388" width="52" height="58" fill="#f59e0b"/>')
    lines.append('  <rect x="690" y="420" width="96" height="24" fill="#eab308"/>')
    lines.append('  <polygon points="782,444 872,444 888,498 782,498" fill="#334155" stroke="#e2e8f0" stroke-width="1.2"/>')
    lines.append('  <text x="832" y="476" text-anchor="middle" fill="#e2e8f0" font-family="monospace" font-size="8.5">1.6 m3</text>')
    _dim_h(lines, 515, 888, 518, "5.30 m Length (3.5 t Payload | 15% Decline Regen)")
    _dim_v(lines, 908, 388, 498, "1.85 m")
    lines.append(
        f'  <text x="490" y="544" fill="#cbd5e1" font-family="monospace" font-size="9">'
        f'3.0 m Advance Round: {uc["excavatedBankPerRound_m3"]:.1f} m3 ({uc["excavatedRockMassPerRound_t"]:.1f} t granite) | '
        f'Cycle: {uc["totalRoundCycle_h"]:.2f} h/round (Drill/Split + Vent + Muck + Bolt + Shotcrete)</text>'
    )

    return _svg_close(
        lines, w, h,
        "Catalog CAD: hardware/oce-mine-underground01/cad/oce_mine_underground01_concept.scad | Underground excavation unauthorized here.",
    )


def render_dwg_bm_06_curves(bundle: dict[str, Any]) -> str:
    """DWG-BM-06: 0-100 km Haul-Distance Spoil NRV Curves & Multi-Site Buy/Rent/DIY TCO Break-Even."""
    w, h = 1120, 600
    lines = _svg_open(w, h, "DWG-BM-06", "SPOIL HAUL-DISTANCE NRV CURVES (0-100 km) & MULTI-SITE BUY / RENT / DIY TCO")

    # Left chart: Off-site Sellable NRV ($/t) vs Haul Distance (0-100 km) across key strata
    lines.append('  <rect x="20" y="64" width="530" height="492" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="34" y="84" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">A. OFF-SITE SPOIL NET REALIZABLE VALUE ($/t) VS HAUL (0-100 km)</text>')
    ox, oy, cw, ch = 84.0, 118.0, 434.0, 310.0
    lines.append(f'  <rect x="{ox:.1f}" y="{oy:.1f}" width="{cw:.1f}" height="{ch:.1f}" fill="#0c1219" stroke="#334155" stroke-width="1"/>')
    # Y-axis range: -25 to +25 $/t (zero line at y = oy + ch/2)
    y_min, y_max = -25.0, 25.0
    zero_y = oy + ch * (y_max / (y_max - y_min))
    lines.append(f'  <line x1="{ox:.1f}" y1="{zero_y:.1f}" x2="{ox + cw:.1f}" y2="{zero_y:.1f}" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="4,3"/>')
    for yv in (-20, -10, 0, 10, 20):
        yy = oy + ch * ((y_max - yv) / (y_max - y_min))
        lines.append(f'  <line x1="{ox - 4:.1f}" y1="{yy:.1f}" x2="{ox:.1f}" y2="{yy:.1f}" stroke="#64748b" stroke-width="1"/>')
        lines.append(f'  <text x="{ox - 8:.1f}" y="{yy + 3:.1f}" text-anchor="end" fill="#94a3b8" font-family="monospace" font-size="9">${yv:+d}</text>')
    for xv in (0, 20, 40, 60, 80, 100):
        xx = ox + cw * (xv / 100.0)
        lines.append(f'  <line x1="{xx:.1f}" y1="{oy + ch:.1f}" x2="{xx:.1f}" y2="{oy + ch + 4:.1f}" stroke="#64748b" stroke-width="1"/>')
        lines.append(f'  <text x="{xx:.1f}" y="{oy + ch + 16:.1f}" text-anchor="middle" fill="#94a3b8" font-family="monospace" font-size="9">{xv} km</text>')

    spoil_matrix = bundle["spoilEconomics"]["matrixByScaleAndStrata"]
    spoil_mansion = spoil_matrix.get("MANSION_600M2_1L") or next(iter(spoil_matrix.values()))
    all_series = [
        ("STRATA_GLACIAL_ALLUVIAL", "Alluvial Sand/Gravel", "#22c55e"),
        ("STRATA_LIMESTONE_BENCH", "Crushed Limestone", "#38bdf8"),
        ("STRATA_GRANITE_BASALT", "Crushed Granite", "#f59e0b"),
        ("STRATA_MIDWEST_CLAY_LOAM", "Midwest Clay/Loam", "#f97316"),
        ("STRATA_MINERALIZED_BELT_HONEST", "Mineralized Belt (Honest)", "#a855f7"),
        ("STRATA_KARST_EXPANSIVE_PEAT_EXCLUSION", "Karst/Peat Exclusion", "#ef4444"),
    ]
    series = [item for item in all_series if item[0] in spoil_mansion][:4]
    for st_idx, (stid, label, col) in enumerate(series):
        curve = spoil_mansion[stid]["haulDistanceNrvCurve"]
        pts = []
        for row in curve:
            dx = float(row["haulDistance_km"])
            dy = max(y_min, min(y_max, float(row["offSiteNrvMidPerSellableTonne_USD"])))
            px = ox + cw * (dx / 100.0)
            py = oy + ch * ((y_max - dy) / (y_max - y_min))
            pts.append(f"{px:.1f},{py:.1f}")
        lines.append(f'  <polyline points="{" ".join(pts)}" fill="none" stroke="{col}" stroke-width="2.2"/>')
        be = spoil_mansion[stid]["economicsSummary_USD"]["offSiteSaleBreakevenHaulDistance_km"]
        be_txt = f"NRV=0 break-even @ {be:.1f} km" if be is not None else "No positive off-site break-even"
        ly = 468 + st_idx * 19
        lines.append(f'  <rect x="42" y="{ly - 9}" width="12" height="10" fill="{col}"/>')
        lines.append(f'  <text x="60" y="{ly}" fill="#e2e8f0" font-family="monospace" font-size="9.2">{_esc(label)} ({_esc(be_txt)})</text>')

    # Right chart: Multi-Site Buy vs Rent vs DIY TCO for Medium 100 m^2 (1, 3, 5, 10 sites)
    lines.append('  <rect x="570" y="64" width="530" height="492" fill="#111a24" stroke="#2c3e50" stroke-width="1"/>')
    lines.append('  <text x="584" y="84" fill="#38bdf8" font-family="monospace" font-size="10.5" font-weight="bold">B. BUY vs RENT vs DIY TCO ($k) ACROSS 1-10 MEDIUM (100 m2) SITES</text>')
    ox2, oy2, cw2, ch2 = 642.0, 118.0, 434.0, 310.0
    lines.append(f'  <rect x="{ox2:.1f}" y="{oy2:.1f}" width="{cw2:.1f}" height="{ch2:.1f}" fill="#0c1219" stroke="#334155" stroke-width="1"/>')
    med_tco = next(
        (c for c in bundle["tcoAnalysis"]["scaleComparisons"] if c["scaleId"] == "MEDIUM_100M2"),
        bundle["tcoAnalysis"]["scaleComparisons"][0],
    )
    max_tco_k = max(
        max(r["buyCommercialNetTco_USD"], r["rentCommercialTotal_USD"], r["diyOpenHardwareNetTco_USD"])
        for r in med_tco["campaigns"]
    ) / 1000.0
    y_top_k = max(200.0, float(int((max_tco_k + 49.0) // 50 * 50)))
    for tick in range(0, int(y_top_k) + 1, int(max(50, y_top_k // 4))):
        yy = oy2 + ch2 * (1.0 - tick / y_top_k)
        lines.append(f'  <line x1="{ox2 - 4:.1f}" y1="{yy:.1f}" x2="{ox2:.1f}" y2="{yy:.1f}" stroke="#64748b" stroke-width="1"/>')
        lines.append(f'  <text x="{ox2 - 8:.1f}" y="{yy + 3:.1f}" text-anchor="end" fill="#94a3b8" font-family="monospace" font-size="9">${tick}k</text>')

    group_w = cw2 / len(med_tco["campaigns"])
    bar_w = 24.0
    for g_idx, camp in enumerate(med_tco["campaigns"]):
        gx = ox2 + g_idx * group_w + group_w * 0.5
        vals = [
            (camp["rentCommercialTotal_USD"] / 1000.0, "#f97316"),
            (camp["buyCommercialNetTco_USD"] / 1000.0, "#38bdf8"),
            (camp["diyOpenHardwareNetTco_USD"] / 1000.0, "#22c55e"),
        ]
        for b_idx, (vk, bcol) in enumerate(vals):
            bh = ch2 * (vk / y_top_k)
            bx = gx - 1.5 * bar_w + b_idx * bar_w + 1
            by = oy2 + ch2 - bh
            lines.append(f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w - 2:.1f}" height="{bh:.1f}" fill="{bcol}"/>')
        lines.append(f'  <text x="{gx:.1f}" y="{oy2 + ch2 + 16:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="monospace" font-size="9.5">{camp["siteCount"]} site(s)</text>')

    lines.append('  <rect x="592" y="458" width="12" height="10" fill="#f97316"/>')
    lines.append('  <text x="610" y="467" fill="#e2e8f0" font-family="monospace" font-size="9.2">Commercial Rental (Lowest cost for 1-3 sites; zero capex lock-in)</text>')
    lines.append('  <rect x="592" y="478" width="12" height="10" fill="#38bdf8"/>')
    lines.append(f'  <text x="610" y="487" fill="#e2e8f0" font-family="monospace" font-size="9.2">Commercial Purchase Net TCO (Break-even vs rent @ {med_tco["buyVsRentBreakevenBuilds"]} builds)</text>')
    lines.append('  <rect x="592" y="498" width="12" height="10" fill="#22c55e"/>')
    lines.append(f'  <text x="610" y="507" fill="#e2e8f0" font-family="monospace" font-size="9.2">DIY Open-Hardware Fleet Net TCO (Break-even vs rent @ {med_tco["diyVsRentBreakevenBuilds"]} builds)</text>')
    lines.append('  <text x="592" y="532" fill="#fbbf24" font-family="monospace" font-size="9">USD_SYNTHETIC_UNQUOTED; fixed realistic LFP battery cycles (10 yr cap)</text>')

    return _svg_close(
        lines, w, h,
        "Haul freight ($0.24/t-km) rapidly erodes low-margin aggregate NRV; on-site reuse beats long-haul sale on mini/medium cuts.",
    )


def render_all_bunker_mining_drawings(bundle: dict[str, Any]) -> dict[str, str]:
    """Render all 6 pure-ASCII CSP-safe Wave 32 engineering blueprints."""
    reject_private_location_data(bundle, "bunkerMiningResult")
    drawings = {
        "DWG-BM-01-bunker-multiscale-plans.svg": render_dwg_bm_01_plans(bundle),
        "DWG-BM-02-bunker-sections-and-shoring.svg": render_dwg_bm_02_sections(bundle),
        "DWG-BM-03-earthmoving-fleet-orthographics.svg": render_dwg_bm_03_earthmoving(bundle),
        "DWG-BM-04-surface-quarry-and-processing-flow.svg": render_dwg_bm_04_quarry(bundle),
        "DWG-BM-05-underground-mining-and-adit-blueprint.svg": render_dwg_bm_05_underground(bundle),
        "DWG-BM-06-spoil-nrv-and-tco-curves.svg": render_dwg_bm_06_curves(bundle),
    }
    for name, svg_text in drawings.items():
        reject_private_location_data(svg_text, f"bunkerMiningDrawing.{name}")
    return drawings


__all__ = [
    "BUNKER_MINING_DRAWING_FILES",
    "render_all_bunker_mining_drawings",
    "render_dwg_bm_01_plans",
    "render_dwg_bm_02_sections",
    "render_dwg_bm_03_earthmoving",
    "render_dwg_bm_04_quarry",
    "render_dwg_bm_05_underground",
    "render_dwg_bm_06_curves",
]

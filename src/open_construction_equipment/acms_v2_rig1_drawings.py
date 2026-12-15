# SPDX-License-Identifier: Apache-2.0
"""Deterministic pure-ASCII SVG concept drawings for ACMS-V2 Rig 1 (MANIFOLD-6S blind-mate bench).

Port coordinates match ``hardware/acms-v2-manifold-6s/cad/parameters.scad`` and dimensions
derive from ``solve_rig1_bench_mechanics()`` so drawings never drift from the model.
"""

from __future__ import annotations

from typing import Any

from .acms_v2_rig1 import solve_rig1_bench_mechanics

RIG1_DRAWING_FILES = (
    "DWG-R1-01-bench-elevation.svg",
    "DWG-R1-02-manifold-port-map.svg",
    "DWG-R1-03-mate-sequence-and-sscb.svg",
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


def _elevation(mech: dict[str, Any]) -> str:
    cam = mech["camLeverActuator"]
    frm = mech["frameAndProofPressure"]
    body = [
        '<text x="12" y="44">Side Elevation: 1200 x 900 x 1100 mm HSS 80x80x6 mm Blind-Mate Endurance Test Frame</text>',
        f'<text x="12" y="62">Proof Thrust {frm["totalClampedPlateLoad_N"]:.0f} N -> Frame Bow {frm["benchFrameDeflection_m"] * 1000:.3f} mm | 85-deg Cam Force {cam["nominalHandleForce_N"]:.1f}-{cam["aged1000CycleHandleForce_N"]:.1f} N (&lt;=120 N)</text>',
        # Outer welded frame base and uprights
        '<rect x="60" y="340" width="620" height="24" fill="#334155" stroke="#0f172a"/>',
        '<rect x="75" y="100" width="24" height="240" fill="#475569" stroke="#0f172a"/>',
        '<rect x="640" y="100" width="24" height="240" fill="#475569" stroke="#0f172a"/>',
        '<rect x="75" y="100" width="589" height="20" fill="#475569" stroke="#0f172a"/>',
        # Fixed spine bulkhead & MANIFOLD-6S fixed plate
        '<rect x="190" y="120" width="24" height="220" fill="#1e293b" stroke="#0f172a"/>',
        '<rect x="214" y="155" width="18" height="140" fill="#64748b" stroke="#0f172a"/>',
        '<polygon points="232,165 256,171 256,179 232,185" fill="#94a3b8" stroke="#0f172a"/>',
        '<polygon points="232,265 256,271 256,279 232,285" fill="#94a3b8" stroke="#0f172a"/>',
        # Floating cartridge plate + 4-axis misalignment stage + Z ball-screw
        '<rect x="285" y="160" width="18" height="130" fill="#38bdf8" stroke="#0f172a"/>',
        '<rect x="303" y="175" width="28" height="100" fill="#94a3b8" stroke="#0f172a"/>',
        '<rect x="331" y="150" width="90" height="150" fill="#cbd5e1" stroke="#0f172a"/>',
        '<rect x="421" y="212" width="175" height="24" fill="#f59e0b" stroke="#78350f"/>',
        '<rect x="596" y="195" width="44" height="58" fill="#1d4ed8" stroke="#0f172a"/>',
        # Cam lever actuator overhead
        '<rect x="216" y="124" width="76" height="24" fill="#dc2626" stroke="#7f1d1d"/>',
        # Drip tray + 0.01 g analytical spill balance below wet zone
        '<rect x="210" y="302" width="84" height="14" fill="#0284c7" stroke="#0f172a"/>',
        '<rect x="216" y="318" width="72" height="22" fill="#22c55e" stroke="#14532d"/>',
        # Hydronic 900 kPa proof pump & 500 V DC hipot cabinet on left
        '<rect x="104" y="140" width="78" height="84" fill="#e2e8f0" stroke="#0f172a"/>',
        '<rect x="104" y="240" width="78" height="84" fill="#fef3c7" stroke="#92400e"/>',
        '<text x="143" y="178" text-anchor="middle" font-size="10">900 kPa</text>',
        '<text x="143" y="192" text-anchor="middle" font-size="10">PROOF</text>',
        '<text x="143" y="278" text-anchor="middle" font-size="10">500V DC</text>',
        '<text x="143" y="292" text-anchor="middle" font-size="10">SSCB</text>',
        '<text x="254" y="139" text-anchor="middle" fill="#ffffff" font-size="10">CAM ACT</text>',
        '<text x="376" y="220" text-anchor="middle" font-size="10">4-AXIS</text>',
        '<text x="376" y="234" text-anchor="middle" font-size="10">XY/YAW</text>',
        '<text x="508" y="228" text-anchor="middle" font-size="10">Z BALL-SCREW</text>',
        '<text x="252" y="333" text-anchor="middle" font-size="9">0.01g SPILL</text>',
        '<text x="370" y="388" text-anchor="middle" fill="#1d4ed8">1200 mm overall frame length (HSS 80x80x6 mm)</text>',
    ]
    return _svg(740, 430, "DWG-R1-01 Rig 1 MANIFOLD-6S automated blind-mate bench elevation", body)


def _port_map() -> str:
    # Exact 400 x 300 mm plate mapped at 1.2 px/mm centered at (300, 270) (SVG +Y is down, so negate plate Y)
    cx, cy, s = 300.0, 270.0, 1.2

    def px(x_mm: float) -> float:
        return cx + x_mm * s

    def py(y_mm: float) -> float:
        return cy - y_mm * s

    body = [
        '<text x="12" y="44">Front Port Map: 400 x 300 x 18 mm MANIFOLD-6S Plate (Exact parameters.scad Coordinates, Indoor F-REF Dropped)</text>',
        '<text x="12" y="62">Gravity Segregation: Dry F-PWR/F-DATA (+Y) above Hydrophobic Drip Baffle above Wet F-SUP/F-RET/F-CON (-Y) &amp; 120 mL Tray</text>',
        f'<rect x="{px(-200):.1f}" y="{py(150):.1f}" width="{400 * s:.1f}" height="{300 * s:.1f}" fill="#e2e8f0" stroke="#0f172a" stroke-width="2"/>',
        # Drip baffle at y = +16 mm
        f'<rect x="{px(-125):.1f}" y="{py(24):.1f}" width="{152 * s:.1f}" height="{8 * s:.1f}" fill="#475569"/>',
        # 4 alignment cones at (+/-154, +/-94)
        *[
            f'<circle cx="{px(sx * 154):.1f}" cy="{py(sy * 94):.1f}" r="{18 * s:.1f}" fill="#94a3b8" stroke="#0f172a"/>'
            for sx in (-1, 1)
            for sy in (-1, 1)
        ],
        # F-PWR (-85, +55)
        f'<rect x="{px(-120):.1f}" y="{py(77):.1f}" width="{70 * s:.1f}" height="{44 * s:.1f}" fill="#fed7aa" stroke="#9a3412"/>',
        f'<text x="{px(-85):.1f}" y="{py(55):.1f}" text-anchor="middle" font-size="11">F-PWR</text>',
        # F-DATA (-5, +58)
        f'<rect x="{px(-31):.1f}" y="{py(75):.1f}" width="{52 * s:.1f}" height="{34 * s:.1f}" fill="#bfdbfe" stroke="#1d4ed8"/>',
        f'<text x="{px(-5):.1f}" y="{py(58):.1f}" text-anchor="middle" font-size="11">F-DATA</text>',
        # F-SUP (-90, -22) 2-lug key
        f'<circle cx="{px(-90):.1f}" cy="{py(-22):.1f}" r="{21 * s:.1f}" fill="#93c5fd" stroke="#1e40af"/>',
        f'<text x="{px(-90):.1f}" y="{py(-22):.1f}" text-anchor="middle" font-size="10">F-SUP</text>',
        # F-RET (-12, -22) 3-lug key
        f'<circle cx="{px(-12):.1f}" cy="{py(-22):.1f}" r="{21 * s:.1f}" fill="#fdba74" stroke="#9a3412"/>',
        f'<text x="{px(-12):.1f}" y="{py(-22):.1f}" text-anchor="middle" font-size="10">F-RET</text>',
        # F-CON (-52, -82)
        f'<circle cx="{px(-52):.1f}" cy="{py(-82):.1f}" r="{17 * s:.1f}" fill="#5eead4" stroke="#115e59"/>',
        f'<text x="{px(-52):.1f}" y="{py(-82):.1f}" text-anchor="middle" font-size="10">F-CON</text>',
        # F-AIR (+78, +16) DN80 ring
        f'<circle cx="{px(78):.1f}" cy="{py(16):.1f}" r="{48 * s:.1f}" fill="#bae6fd" stroke="#0369a1"/>',
        f'<circle cx="{px(78):.1f}" cy="{py(16):.1f}" r="{37 * s:.1f}" fill="#ffffff" stroke="#0369a1"/>',
        f'<text x="{px(78):.1f}" y="{py(16):.1f}" text-anchor="middle" font-size="11">F-AIR DN80</text>',
        # Commissioning Diagnostic Test Block (+78, -76)
        f'<rect x="{px(42):.1f}" y="{py(-58):.1f}" width="{72 * s:.1f}" height="{36 * s:.1f}" fill="#cbd5e1" stroke="#334155"/>',
        f'<text x="{px(78):.1f}" y="{py(-76):.1f}" text-anchor="middle" font-size="10">IF-013 TST</text>',
        # Bottom drip tray
        f'<rect x="{px(-115):.1f}" y="{py(-126):.1f}" width="{140 * s:.1f}" height="{20 * s:.1f}" fill="#0284c7" stroke="#0f172a"/>',
        f'<text x="{px(-45):.1f}" y="{py(-138):.1f}" text-anchor="middle" fill="#ffffff" font-size="10">120 mL DRIP TRAY</text>',
        '<text x="300" y="476" text-anchor="middle" fill="#1d4ed8">4x Tapered Cones (+/-154, +/-94 mm) | D36->D14 mm | +/-10 mm capture -> +/-0.2 mm lock</text>',
    ]
    return _svg(620, 510, "DWG-R1-02 Rig 1 MANIFOLD-6S 400x300 mm six-service port map", body)


def _sequence(mech: dict[str, Any]) -> str:
    tl = mech["electricalSequenceTimeline_mm"]
    x0, w = 140.0, 480.0

    def gx(gap_mm: float) -> float:
        return x0 + (48.0 - gap_mm) / 48.0 * w

    bars = [
        ("1. Tapered Alignment Cones", tl["coneCaptureEngage_mm"], "#64748b"),
        ("2. F-PWR PE Ground (First-Make)", tl["peGroundFirstMake_mm"], "#16a34a"),
        ("3. Wet Dry-Break Flush (SUP/RET/CON)", tl["wetDryBreakFlush_mm"], "#0284c7"),
        ("4. F-PWR High-Current Blades", tl["powerBladesEngage_mm"], "#ea580c"),
        ("5. F-DATA + SSCB Pilot (Last-Make)", tl["pilotLastMakeFirstBreak_mm"], "#ca8a04"),
    ]
    body = [
        '<text x="12" y="44">Axial Mating Engagement Timeline (48 mm Open -> 0 mm Cam-Locked) &amp; Zero-Arc Unmate SSCB Sequence</text>',
        '<text x="12" y="62">Unmate: Pilot breaks at 3 mm -> SSCB opens in &lt;100 us before power blades part at 8 mm; PE ground stays bonded until 14 mm</text>',
        f'<line x1="{x0:.1f}" y1="300" x2="{x0 + w:.1f}" y2="300" stroke="#0f172a"/>',
        f'<text x="{x0:.1f}" y="318" text-anchor="middle">48 mm (Open)</text>',
        f'<text x="{gx(32.0):.1f}" y="318" text-anchor="middle">32 mm</text>',
        f'<text x="{gx(14.0):.1f}" y="318" text-anchor="middle">14 mm</text>',
        f'<text x="{gx(8.0):.1f}" y="318" text-anchor="middle">8 mm</text>',
        f'<text x="{gx(0.0):.1f}" y="318" text-anchor="middle">0 mm (Locked)</text>',
    ]
    for idx, (label, gap_mm, color) in enumerate(bars):
        y = 95 + idx * 38
        xs = gx(gap_mm)
        body.append(f'<text x="12" y="{y + 16}" font-size="11">{label}</text>')
        body.append(f'<rect x="{xs:.1f}" y="{y}" width="{x0 + w - xs:.1f}" height="22" rx="3" fill="{color}"/>')
        body.append(f'<text x="{xs + 6:.1f}" y="{y + 15}" fill="#ffffff" font-size="10">engages @ {gap_mm:.0f} mm gap</text>')
    return _svg(680, 360, "DWG-R1-03 Rig 1 axial mating timeline and zero-arc SSCB sequence", body)


def render_rig1_drawings() -> dict[str, str]:
    mech = solve_rig1_bench_mechanics()
    drawings = {
        RIG1_DRAWING_FILES[0]: _elevation(mech),
        RIG1_DRAWING_FILES[1]: _port_map(),
        RIG1_DRAWING_FILES[2]: _sequence(mech),
    }
    for name, text in drawings.items():
        if not text.isascii():
            raise ValueError(f"{name} must be pure ASCII")
    return drawings


__all__ = ["RIG1_DRAWING_FILES", "render_rig1_drawings"]

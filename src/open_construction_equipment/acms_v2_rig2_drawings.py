# SPDX-License-Identifier: Apache-2.0
"""Deterministic pure-ASCII SVG concept drawings for the ACMS-V2 Rig 2 bench coupon die.

Dimensions come from ``solve_rig2_die_mechanics`` so drawings cannot drift from the
screening model. Drawings are concept references, never released fabrication drawings.
"""

from __future__ import annotations

from typing import Any

from .acms_v2_rig2 import solve_rig2_die_mechanics, solve_rig2b_adjustable_wall_and_hollow_core

RIG2_DRAWING_FILES = (
    "DWG-R2-01-die-section.svg",
    "DWG-R2-02-die-plan.svg",
    "DWG-R2-03-press-cycle.svg",
    "DWG-R2-04-adjustable-wedge-and-hollow-core.svg",
)
_BANNER = "CONCEPT ONLY - AGENT_AUTHORED_UNREVIEWED - NOT FOR FABRICATION"


def _mm(value_m: float) -> float:
    return value_m * 1000.0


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


def _dim_h(x1: float, x2: float, y: float, label: str) -> list[str]:
    return [
        f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" stroke="#1d4ed8" stroke-width="1"/>',
        f'<line x1="{x1:.1f}" y1="{y - 5:.1f}" x2="{x1:.1f}" y2="{y + 5:.1f}" stroke="#1d4ed8"/>',
        f'<line x1="{x2:.1f}" y1="{y - 5:.1f}" x2="{x2:.1f}" y2="{y + 5:.1f}" stroke="#1d4ed8"/>',
        f'<text x="{(x1 + x2) / 2:.1f}" y="{y - 6:.1f}" text-anchor="middle" fill="#1d4ed8">{label}</text>',
    ]


def _dim_v(x: float, y1: float, y2: float, label: str) -> list[str]:
    return [
        f'<line x1="{x:.1f}" y1="{y1:.1f}" x2="{x:.1f}" y2="{y2:.1f}" stroke="#1d4ed8" stroke-width="1"/>',
        f'<line x1="{x - 5:.1f}" y1="{y1:.1f}" x2="{x + 5:.1f}" y2="{y1:.1f}" stroke="#1d4ed8"/>',
        f'<line x1="{x - 5:.1f}" y1="{y2:.1f}" x2="{x + 5:.1f}" y2="{y2:.1f}" stroke="#1d4ed8"/>',
        f'<text x="{x + 8:.1f}" y="{(y1 + y2) / 2:.1f}" fill="#1d4ed8">{label}</text>',
    ]


def _section(die: dict[str, Any]) -> str:
    s = 1.3  # px per mm
    outer = _mm(die["dieOuterSide_m"])
    bore = _mm(die["cavitySide_m"])
    depth = _mm(die["dieBoreDepth_m"])
    wall = _mm(die["wallThickness_m"])
    fill = _mm(die["fillDepth_m"])
    height = _mm(die["compactedHeight_m"])
    cx, top = 300.0, 90.0
    left = cx - outer * s / 2
    bore_l = cx - bore * s / 2
    body: list[str] = []
    body.append(f'<rect x="{left:.1f}" y="{top:.1f}" width="{wall * s:.1f}" height="{depth * s:.1f}" fill="#cbd5e1" stroke="#0f172a"/>')
    body.append(f'<rect x="{bore_l + bore * s:.1f}" y="{top:.1f}" width="{wall * s:.1f}" height="{depth * s:.1f}" fill="#cbd5e1" stroke="#0f172a"/>')
    # Loose fill at start of cycle (dashed) and pressed coupon at bottom.
    body.append(
        f'<rect x="{bore_l:.1f}" y="{top + (depth - fill) * s:.1f}" width="{bore * s:.1f}" height="{(fill - height) * s:.1f}" '
        'fill="none" stroke="#92400e" stroke-dasharray="5,3"/>'
    )
    body.append(f'<rect x="{bore_l:.1f}" y="{top + (depth - height) * s:.1f}" width="{bore * s:.1f}" height="{height * s:.1f}" fill="#d6b88e" stroke="#78350f"/>')
    body.append(f'<text x="{cx:.1f}" y="{top + (depth - height / 2) * s:.1f}" text-anchor="middle">PRESSED COUPON</text>')
    # Upper punch engaged to loose-fill depth; lower pusher beneath die.
    punch_h = 90.0
    body.append(
        f'<rect x="{bore_l + 0.04 * s:.1f}" y="{top - 20 - punch_h:.1f}" width="{bore * s - 0.08 * s:.1f}" height="{punch_h + 20 + (depth - fill) * s:.1f}" '
        'fill="#94a3b8" stroke="#0f172a" opacity="0.55"/>'
    )
    body.append(f'<text x="{cx:.1f}" y="{top - 40:.1f}" text-anchor="middle">UPPER PUNCH (RAM)</text>')
    body.append(
        f'<rect x="{bore_l + 0.04 * s:.1f}" y="{top + depth * s:.1f}" width="{bore * s - 0.08 * s:.1f}" height="40" fill="#94a3b8" stroke="#0f172a"/>'
    )
    body.append(f'<text x="{cx:.1f}" y="{top + depth * s + 28:.1f}" text-anchor="middle">LOWER PUSHER / SPACER</text>')
    body.append(f'<rect x="{left - 30:.1f}" y="{top + depth * s + 40:.1f}" width="{outer * s + 60:.1f}" height="16" fill="#64748b"/>')
    body.append(f'<text x="{cx:.1f}" y="{top + depth * s + 70:.1f}" text-anchor="middle">BOLSTER</text>')
    body += _dim_h(left, left + outer * s, top + depth * s + 100, f"{outer:.0f} mm outer")
    body += _dim_h(bore_l, bore_l + bore * s, top + depth * s + 130, f"{bore:.0f} mm bore (nominal)")
    right = left + outer * s
    body += _dim_v(right + 30, top, top + depth * s, f"{depth:.0f} depth")
    body += _dim_v(right + 130, top + (depth - fill) * s, top + depth * s, f"{fill:.0f} fill")
    body += _dim_v(right + 230, top + (depth - height) * s, top + depth * s, f"{height:.0f} pressed")
    body.append(f'<text x="12" y="44">Section A-A through the monobloc die, one cycle: loose fill (dashed) to pressed coupon</text>')
    body.append(f'<text x="12" y="62">Compensated cavity {_mm(die["springbackBudget"]["compensatedCavitySide_m"]):.3f} mm; punch radial clearance {_mm(die["punchToBoreRadialClearance_m"]):.3f} mm; 0.10 deg exit relief</text>')
    return _svg(820, 720, "DWG-R2-01 Rig 2 bench die section A-A", body)


def _plan(die: dict[str, Any]) -> str:
    s = 1.6
    outer = _mm(die["dieOuterSide_m"])
    bore = _mm(die["cavitySide_m"])
    cx, cy = 260.0, 260.0
    left, top = cx - outer * s / 2, cy - outer * s / 2
    body = [
        f'<rect x="{left:.1f}" y="{top:.1f}" width="{outer * s:.1f}" height="{outer * s:.1f}" fill="#cbd5e1" stroke="#0f172a"/>',
        f'<rect x="{cx - bore * s / 2:.1f}" y="{cy - bore * s / 2:.1f}" width="{bore * s:.1f}" height="{bore * s:.1f}" rx="3" fill="#ffffff" stroke="#0f172a"/>',
    ]
    pitch = 95.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            body.append(f'<circle cx="{cx + sx * pitch * s:.1f}" cy="{cy + sy * pitch * s:.1f}" r="{9 * s:.1f}" fill="#ffffff" stroke="#0f172a"/>')
    body.append(f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle">BORE</text>')
    body += _dim_h(left, left + outer * s, top + outer * s + 40, f"{outer:.0f} mm")
    body += _dim_h(cx - bore * s / 2, cx + bore * s / 2, top - 22, f"{bore:.0f} mm bore, 2 mm corner radius")
    body += _dim_v(left + outer * s + 30, cy - pitch * s, cy + pitch * s, f"{2 * pitch:.0f} mm hole pitch")
    body.append('<text x="12" y="44">Plan view: 4 x D18 mounting holes to bolster, bore EDM-finished, Ra 0.4 um target</text>')
    body.append(f'<text x="12" y="62">Wall {_mm(die["wallThickness_m"]):.0f} mm, die mass {die["dieMass_kg"]:.1f} kg (assumed AR400-class monobloc)</text>')
    return _svg(560, 560, "DWG-R2-02 Rig 2 bench die plan view", body)


def _cycle() -> str:
    # Ramp 2 MPa/s to 20 MPa (10 s), dwell 5 s, unload at 4 MPa/s (5 s), then eject and retract.
    x0, y0, w, h = 70.0, 90.0, 480.0, 240.0
    t_total = 10.0 + 5.0 + 5.0 + 10.0
    pts = [(0.0, 0.0), (10.0, 20.0), (15.0, 20.0), (20.0, 0.0), (t_total, 0.0)]
    poly = " ".join(f"{x0 + t / t_total * w:.1f},{y0 + h - p / 25.0 * h:.1f}" for t, p in pts)
    body = [
        f'<line x1="{x0}" y1="{y0 + h}" x2="{x0 + w}" y2="{y0 + h}" stroke="#0f172a"/>',
        f'<line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y0 + h}" stroke="#0f172a"/>',
        f'<polyline points="{poly}" fill="none" stroke="#b91c1c" stroke-width="2"/>',
        f'<line x1="{x0}" y1="{y0 + h - 20 / 25 * h:.1f}" x2="{x0 + w}" y2="{y0 + h - 20 / 25 * h:.1f}" stroke="#16a34a" stroke-dasharray="4,3"/>',
        f'<line x1="{x0}" y1="{y0 + h - 21 / 25 * h:.1f}" x2="{x0 + w}" y2="{y0 + h - 21 / 25 * h:.1f}" stroke="#b91c1c" stroke-dasharray="2,3"/>',
        f'<text x="{x0 + w - 4}" y="{y0 + h - 20 / 25 * h - 4:.1f}" text-anchor="end" fill="#16a34a">20 MPa target</text>',
        f'<text x="{x0 + w - 4}" y="{y0 + h - 21 / 25 * h - 14:.1f}" text-anchor="end" fill="#b91c1c">21 MPa overpressure latch</text>',
        f'<text x="{x0 + 0.04 * w:.1f}" y="{y0 + h + 18}">RAMP 10 s</text>',
        f'<text x="{x0 + 0.42 * w:.1f}" y="{y0 + h + 18}">DWELL 5 s</text>',
        f'<text x="{x0 + 0.62 * w:.1f}" y="{y0 + h + 18}">UNLOAD 5 s</text>',
        f'<text x="{x0 + 0.84 * w:.1f}" y="{y0 + h + 18}">EJECT/RETRACT</text>',
        f'<text x="{x0 - 8}" y="{y0 + 4}" text-anchor="end">25</text>',
        f'<text x="{x0 - 8}" y="{y0 + h + 4}" text-anchor="end">0</text>',
        f'<text x="{x0 - 56}" y="{y0 + h / 2:.1f}">MPa</text>',
        '<text x="12" y="44">Nominal sequencer profile (rig2_press_cycle.hpp): fill check, 2 MPa/s ramp, dwell, unload, eject</text>',
        '<text x="12" y="62">Permissive loss, overpressure, overtravel or NaN telemetry latches a fault and dumps to tank</text>',
    ]
    return _svg(620, 420, "DWG-R2-03 Rig 2 press cycle profile", body)


def _wedge_and_hollow_core(rig2b: dict[str, Any]) -> str:
    w = rig2b["splitWedgeAdjustableWall"]
    rel = rig2b["postUnloadWallReleaseEjection"]
    hc = rig2b["hollowCoreAndInterlockInsertModeB"]
    cx, top = 360.0, 100.0
    body = [
        '<text x="12" y="44">Rig 2B Split 5-deg Self-Locking Wedge Wall + Post-Unload Release + Mode B 35% Hollow-Core Insert</text>',
        f'<text x="12" y="62">SF_lock = {w["selfLockingSafetyFactor"]:.2f} (zero backdrive @ 20 MPa) | Trim +/-{w["totalCavityWidthTrimRange_m"] * 1000:.2f} mm | Eject cut {rel["ejectionForceReductionPct"]:.0f}%</text>',
        # Outer containment bolster (320 mm wide)
        f'<rect x="{cx - 210:.1f}" y="{top:.1f}" width="60" height="290" fill="#475569" stroke="#0f172a"/>',
        f'<rect x="{cx + 150:.1f}" y="{top:.1f}" width="60" height="290" fill="#475569" stroke="#0f172a"/>',
        # Paired 5-deg tapered wedges (polygon)
        f'<polygon points="{cx - 150:.1f},{top:.1f} {cx - 115:.1f},{top:.1f} {cx - 130:.1f},{top + 290:.1f} {cx - 150:.1f},{top + 290:.1f}" fill="#f59e0b" stroke="#78350f"/>',
        f'<polygon points="{cx + 150:.1f},{top:.1f} {cx + 115:.1f},{top:.1f} {cx + 130:.1f},{top + 290:.1f} {cx + 150:.1f},{top + 290:.1f}" fill="#f59e0b" stroke="#78350f"/>',
        # Movable 25 mm hardened wear plates
        f'<polygon points="{cx - 115:.1f},{top:.1f} {cx - 90:.1f},{top:.1f} {cx - 90:.1f},{top + 290:.1f} {cx - 130:.1f},{top + 290:.1f}" fill="#cbd5e1" stroke="#0f172a"/>',
        f'<polygon points="{cx + 115:.1f},{top:.1f} {cx + 90:.1f},{top:.1f} {cx + 90:.1f},{top + 290:.1f} {cx + 130:.1f},{top + 290:.1f}" fill="#cbd5e1" stroke="#0f172a"/>',
        # Pressed hollow coupon with 1x central D100.1 mm tapered core pin (24.6 mm perimeter earth web) and 15 mm shear key
        f'<rect x="{cx - 90:.1f}" y="{top + 110:.1f}" width="180" height="180" fill="#d6b88e" stroke="#78350f"/>',
        f'<rect x="{cx - 60:.1f}" y="{top + 95:.1f}" width="120" height="195" fill="#94a3b8" stroke="#0f172a"/>',
        # Upper trapezoidal shear-key punch face (clear of central core pin bore)
        f'<polygon points="{cx - 90:.1f},{top + 90:.1f} {cx + 90:.1f},{top + 90:.1f} {cx + 90:.1f},{top + 110:.1f} {cx + 76:.1f},{top + 110:.1f} {cx + 72:.1f},{top + 125:.1f} {cx + 64:.1f},{top + 125:.1f} {cx + 60:.1f},{top + 110:.1f} {cx - 60:.1f},{top + 110:.1f} {cx - 64:.1f},{top + 125:.1f} {cx - 72:.1f},{top + 125:.1f} {cx - 76:.1f},{top + 110:.1f} {cx - 90:.1f},{top + 110:.1f}" fill="#64748b" stroke="#0f172a"/>',
        # Bolster base & wedge release actuator callouts
        f'<rect x="{cx - 220:.1f}" y="{top + 290:.1f}" width="440" height="24" fill="#334155"/>',
        f'<text x="{cx:.1f}" y="{top + 306:.1f}" text-anchor="middle" fill="#ffffff">BOLSTER BASE + TWIN {rel["releaseActuatorCapacityPerWall_N"] / 1000:.0f} kN WEDGE RELEASE CYLINDERS</text>',
        f'<text x="{cx - 132:.1f}" y="{top + 150:.1f}" text-anchor="middle" font-size="10">5 deg</text>',
        f'<text x="{cx + 132:.1f}" y="{top + 150:.1f}" text-anchor="middle" font-size="10">5 deg</text>',
        f'<text x="{cx:.1f}" y="{top + 200:.1f}" text-anchor="middle" font-size="10">CENTRAL PIN D={hc["corePinMeanDiameter_m"] * 1000:.1f} mm</text>',
        f'<text x="12" y="{top + 345:.1f}">Mode B Core Pin: 1x central D={hc["corePinMeanDiameter_m"] * 1000:.1f} mm ({hc["corePinDraftAngle_deg"]:.2f} deg draft, {hc["minEarthWebThickness_m"] * 1000:.1f} mm earth web, 35% void, {hc["compactionForceAt20MPa_N"] / 1000:.1f} kN @ 20 MPa)</text>',
        f'<text x="12" y="{top + 365:.1f}">Post-Unload Release (2-face mu={w["wedgeBackFrictionCoeff"]:.2f}/{w["wedgeFrictionCoeff"]:.2f}): retract {rel["wallReleaseAxialRetract_m"] * 1000:.1f} mm ({rel["wedgePullForcePerWall_N"] / 1000:.2f} kN pull, {rel["wedgeBreakawayPull1p5xPerWall_N"] / 1000:.2f} kN 1.5x vs {rel["releaseActuatorCapacityPerWall_N"] / 1000:.0f} kN SF={rel["releaseActuatorSafetyFactor"]:.2f})</text>',
        f'<text x="12" y="{top + 385:.1f}">Wall relief {rel["lateralReliefPerWall_m"] * 1000:.2f} mm/wall -> {rel["wallReleasedEjectionForce_N"] / 1000:.1f} kN eject | Labyrinth wipers ({w["labyrinthWiperClearance_m"] * 1000:.2f} mm step)</text>',
    ]
    return _svg(740, 530, "DWG-R2-04 Rig 2B adjustable wedge wall and 35% hollow-core insert", body)


def render_rig2_drawings() -> dict[str, str]:
    die = solve_rig2_die_mechanics()
    rig2b = solve_rig2b_adjustable_wall_and_hollow_core()
    drawings = {
        RIG2_DRAWING_FILES[0]: _section(die),
        RIG2_DRAWING_FILES[1]: _plan(die),
        RIG2_DRAWING_FILES[2]: _cycle(),
        RIG2_DRAWING_FILES[3]: _wedge_and_hollow_core(rig2b),
    }
    for name, text in drawings.items():
        if not text.isascii():
            raise ValueError(f"{name} must be pure ASCII")
    return drawings


__all__ = ["RIG2_DRAWING_FILES", "render_rig2_drawings"]

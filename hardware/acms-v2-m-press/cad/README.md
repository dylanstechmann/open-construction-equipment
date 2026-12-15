<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-M-PRESS visualization-only CAD

This OpenSCAD source depicts a conceptual envelope for **ACMS-V2-M-PRESS** (`V2P`), a `6.06 x 2.44 x 2.89 m` (ISO 20-ft High-Cube containerized) dual-cavity `20 MPa` dry-compaction macro-block press: an open-sided ISO 1CC structural container frame with eight corner castings, heavy perimeter skid rails, and four `200 mm` corner posts; a West-zone `1.65 m`-wide raw crushed-earth feed hopper with interlocked crimson safety grate, gravimetric ~7% LC3/lime-pozzolan dosing day-bin, and horizontal dry-damp ribbon blender; a Center-zone closed-loop 4-column forged tie-rod press frame reacting twin `3.4125 MN` (`460 mm` OD) compaction cylinders, a guided `1700 x 900 mm` upper compaction platen, dual `750 x 350 x 400 mm` hardened die cavities, and a lower hydraulic ejector ram; and an East-zone `1.55 m` powered outfeed roller conveyor staging freshly pressed `35%`-void hollow-core interlocking macro-blocks beneath an inline laser `+/-0.3 mm` dimensional verifier arch, flanked by an accumulator-assisted high-pressure HPU (three nitrogen piston accumulators) and a sealed press PLC / safety relay cabinet.

It is **not** manufacturing CAD, a structural press-frame calculation, an ASME pressure-vessel dossier, an ISO 16092 safety certification, or a construction drawing. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-v2-m-press/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_v2_m_press_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-v2-m-press/cad/acms_v2_m_press_concept.scad
openscad -o build/acms_v2_m_press_concept.stl hardware/acms-v2-m-press/cad/acms_v2_m_press_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure constants and basic arithmetic compatible with `fabrication_readiness._parse_scad_parameters`, and exposes `ram_stroke_frac` (`0.0`..`1.0`) and `ejector_frac` (`0.0`..`1.0`) so researchers can preview dual-cavity compaction stroke descent and lower hydraulic block ejection cleanly.
- At the default home pose (`ram_stroke_frac = 0.0`, `ejector_frac = 0.0`), the exported 2-manifold STL matches the exact `6060 x 2440 x 2890 mm` ISO 20-ft High-Cube envelope (`6.06 x 2.44 x 2.89 m`).
- Do not derive tie-rod thread diameters, crown/bolster plate thicknesses, die-wall draft angles, hydraulic manifold bores, or functional-safety clearances from this visualization model.

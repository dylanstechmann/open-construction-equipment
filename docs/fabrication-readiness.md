<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Fabrication Readiness Audit (`oce fab-readiness`)

> **CONCEPT ONLY — NOT FOR FABRICATION OR CONSTRUCTION.** This document and the generated [`examples/fabrication-readiness/readiness.json`](../examples/fabrication-readiness/readiness.json) artifact describe an offline, AI-assisted, pure Python standard-library concept and mesh readiness audit for Open Construction Equipment. No external CAD, OpenSCAD, Blender, FreeCAD, MuJoCo, or slicer binary is invoked. All audited assets are full-scale conceptual models capped at `R0`–`R1` (`non_printable_full_scale_concept`, `slicing_applicable=false`), lifecycle gates `G0`–`G7` remain **`not_met`**, and BUNKER-01 human gates `BG-001`–`BG-015` remain **`UNRESOLVED`**.

## Purpose and scope

`open_construction_equipment.fabrication_readiness` inspects the checked-out OpenSCAD concept sources and the deterministic synthetic Wavefront OBJ scene in memory using only Python stdlib (`dependencies = []`):

1. **`ctl01_concept` (`R0`)** — Audits [`hardware/ctl01/cad/ctl01_concept.scad`](../hardware/ctl01/cad/ctl01_concept.scad) and [`hardware/ctl01/cad/parameters.scad`](../hardware/ctl01/cad/parameters.scad) (`CERN-OHL-S-2.0`): verifies SPDX headers, non-fabrication disclaimers, balanced delimiters, and AST-parsed parameters (`machine_width = 1500.0 mm`, nominal envelope `2620.875 × 1500 × 2066.25 mm`).
2. **`bunker01_concept` (`R0`)** — Audits [`projects/bunker01/cad/bunker01_concept.scad`](../projects/bunker01/cad/bunker01_concept.scad) and [`projects/bunker01/cad/parameters.scad`](../projects/bunker01/cad/parameters.scad) (`CERN-OHL-S-2.0`): verifies SPDX headers, `NOT FOR CONSTRUCTION` disclaimers, balanced delimiters, and AST-parsed internal dimensions (`4000 × 3000 × 2400 mm`, outer `4500 × 3500 × 2950 mm`, excavation envelope `6000 × 5000 × 3650 mm`).
3. **`mpg01_concept` (`R0`)** — Audits [`hardware/mpg01/cad/mpg01_concept.scad`](../hardware/mpg01/cad/mpg01_concept.scad) and [`hardware/mpg01/cad/parameters.scad`](../hardware/mpg01/cad/parameters.scad) (`CERN-OHL-S-2.0`): verifies SPDX headers, non-fabrication disclaimers, balanced delimiters, and AST-parsed parameters (including OpenSCAD booleans; 2-level × 3-bay outer structural envelope `8930 × 5500 × 4400 mm` including side HPU and anchor baseplates, exceeding the `220 × 220 × 250 mm` reference print bed).
4. **Five Tier A ACMS hardware concept packages (`acms_printer01_concept`, `acms_batcher01_concept`, `acms_carrier01_concept`, `acms_crawler_m2_concept`, `acms_rail_arm01_concept`, all `R0`)** — Audits `hardware/acms-*/cad/*_concept.scad` and `parameters.scad` (`CERN-OHL-S-2.0`): verifies SPDX headers, non-fabrication disclaimers, balanced delimiters, `include <parameters.scad>`, kinematic preview fractions in `[0, 1]`, and exact mm envelope alignment with `equipment-database.json` (`6000×3000×4000`, `4200×2200×3600`, `14000×2500×1100`, `1100×700×1450`, and `3200×1200×2100 mm`, all exceeding `220 × 220 × 250 mm`).
5. **`cad_scene_obj` (`R1`)** — Loads [`examples/cad/synthetic-scene.json`](../examples/cad/synthetic-scene.json) (`CC-BY-SA-4.0`) via `cad_blender.load_cad_scene`, generates `scene.obj` / `scene.mtl` in memory via `cad_blender.export_wavefront`, verifies pure-stdlib Wavefront mesh topology (`56` vertices, `84` triangles, `126` edges, `7` closed components, Euler characteristic `14`, `0` boundary edges, `0` non-manifold edges/vertices, `0` degenerate faces, positive signed volume `156.352 m³`), and pins `scene.obj` SHA-256 (`51d0206423d4012b079569814c2f50c415cbf7182a41c023c5a8470d19fa0989`, `2952` bytes). Because the scene bounding box (`20000 × 16000 × 2700 mm`) and every individual body (smallest: `tool_crate` at `800 × 800 × 800 mm`) exceed the `220 × 220 × 250 mm` reference print bed, it is marked `non_printable_full_scale_concept` with `slicing_applicable=false` and capped at `R1`.
6. **`showroom_obj` (`R1`)** — Loads [`hardware/catalog/equipment-database.json`](../hardware/catalog/equipment-database.json) (`CC-BY-SA-4.0`), generates the collective 19-item showroom `showroom.obj` / `showroom.mtl` in memory via `equipment_catalog.export_showroom_wavefront`, verifies watertight/manifold/outward-wound topology (`4750` vertices, `8128` triangles, `12192` edges, `343` closed components, Euler characteristic `686`, `0` boundary edges, `0` non-manifold edges/vertices, `0` degenerate faces, positive signed volume `107.838851 m³`, bounding box `24625 × 26795 × 4400 mm` with every individual equipment body exceeding `220 × 220 × 250 mm`), and caps readiness at `R1` (`non_printable_full_scale_concept`, `slicing_applicable=false`).

## Readiness scale (`R0`–`R5`) and gate mapping

| Level | Meaning | Tool / concept boundary |
|---|---|---|
| `R0` | Concept CAD or illustrative un-meshed model; non-printable or unverified geometry | Assigned to `ctl01_concept`, `bunker01_concept`, `mpg01_concept`, and all 5 `acms_*_concept` assets |
| `R1` | Pure-stdlib verified watertight positive-volume concept mesh; non-printable full-scale or unsliced | Ceiling for `non_printable_full_scale_concept`; assigned to `cad_scene_obj` and `showroom_obj` |
| `R2` | Offline slicer-checked printable geometry within build bed | Automated tool ceiling; rejected on `non_printable_full_scale_concept` |
| `R3` | Measured physical prototype bench record (human measurement file with uncertainty, zero PII) | Cannot be assigned by automated tools |
| `R4` | Repeated/reviewed pre-release physical evidence (human measurement file) | Cannot be assigned by automated tools |
| `R5` | Manual owner release only | Forbidden in any automated tool output or measurement file |

- **Lifecycle gates (`G0`–`G7`):** Every gate from [`docs/validation-and-release.md`](validation-and-release.md) (`G0 concept baseline` through `G7 physical autonomy trial`) remains **`not_met`** (`human_signoff_present: false`).
- **BUNKER-01 human gates (`BG-001`–`BG-015`):** Verified via `bunker.load_bunker_registers` against [`projects/bunker01/construction/quality-gates.csv`](../projects/bunker01/construction/quality-gates.csv); all 15 gates remain **`UNRESOLVED`** (`acceptance_performed: false`, `construction_authorized: false`). Any resolved gate fails both the builder and validator closed.

## CLI usage and packaging boundary

Run from a full source checkout:

```sh
PYTHONPATH=src python3 -B -m open_construction_equipment fab-readiness --check
PYTHONPATH=src python3 -B -m open_construction_equipment fab-readiness --json
PYTHONPATH=src python3 -B -m open_construction_equipment fab-readiness --out examples/fabrication-readiness/readiness.json
```

**Apache-2.0 / CERN-OHL-S-2.0 packaging boundary:** `pyproject.toml` intentionally keeps `CERN-OHL-S-2.0` `.scad` files out of the distributed `Apache-2.0` wheel. Consequently:

- `oce validate` (`validation.py`) runs the fabrication-readiness check only when `full_repository` is `True` (`source-repository` scope), so `oce validate` inside an installed wheel (`package-resources` scope) passes cleanly without `.scad` files.
- `oce fab-readiness` fails closed with **exit code `2`** whenever required `.scad` source files are absent (including inside an installed wheel or with `--root <wheel_or_empty_dir>`).

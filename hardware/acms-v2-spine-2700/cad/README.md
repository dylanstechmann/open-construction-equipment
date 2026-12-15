<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# ACMS-V2-SPINE-2700 visualization-only CAD

This OpenSCAD source depicts a conceptual architectural and mechanical bay module for **ACMS-V2-SPINE-2700** (`V2B`), the `2.40 x 2.20 x 2.70 m` (`2400 x 2200 x 2700 mm`) modular internal structural service spine section:

- **Cantilevered C-frame structural steel spine (`2400 x 2200 x 2700 mm`)**: three `100 x 100 mm` rear structural steel stanchions (`0 mm` exterior wall recess), through-bolted M12 Grade 8.8 horizontal steel spine channels with visible 4-bolt bracket bosses (`SF = 9.86 >= 4.0`), bay-front jamb columns, and cantilevered ceiling portal beams leaving the entire **`1500 mm` wide x `2700 mm` tall service aisle** column-free.
- **Segregated overhead utility corridor (`+405 mm` overhead clearance above `1.80 m` blades)**: top `48 V / 384 V` recycled-Al DC busway and OT data tray (`>= 200 mm` strictly above water), lower insulated PP-R `F-SUP`/`F-RET` hydronic headers with motorized shutoffs, `F-AIR` ERV trunk duct with a motorized 60-minute combination fire/smoke damper, and an overhead hoist rail.
- **Bay 1 (extractable `1.80 m` thermal + ERV blade cartridge)**: `<150 g` hermetic R290/CO2 monobloc heat-pump + ERV blade riding on twin telescopic steel extraction rails into a rear `ACMS-V2-MANIFOLD-6S` docking plate behind a `60 mm` hinged 60-minute fire-rated shutter door.
- **Bay 2 (SSCB switchgear + hydronic/water-heater & `10 kW` fast dock)**: upper self-testing Solid-State Circuit Breaker (**SSCB**) + DC busway metering cartridge stacked vertically above a modular water-heater/hydronic cartridge and `10 kW` `48 V 5 kWh` fast-charge dock (zero module-behind-module layering) over a continuous `2%` floor spill drain trench with leak sensors, behind a second `60 mm` hinged 60-minute fire-rated shutter door.

It is **not** manufacturing CAD, a structural building drawing, a UL/EN fire-assembly listing, or an electrical switchgear schematic. All parameters are visual display assumptions derived from unvalidated concept targets (`hardware/acms-v2-spine-2700/design-inputs.json`).

## Render with OpenSCAD

If OpenSCAD is installed, from the repository root:

```sh
mkdir -p build
openscad -o build/acms_v2_spine_2700_concept.png --render --imgsize=1280,960 --viewall --autocenter --projection=p hardware/acms-v2-spine-2700/cad/acms_v2_spine_2700_concept.scad
openscad -o build/acms_v2_spine_2700_concept.stl hardware/acms-v2-spine-2700/cad/acms_v2_spine_2700_concept.scad
openscad -o build/acms_v2_spine_2700_open.stl -D shutter_open_frac=1.0 -D cartridge_pull_frac=0.8 hardware/acms-v2-spine-2700/cad/acms_v2_spine_2700_concept.scad
```

## Parametric workflow notes

- `parameters.scad` defines all geometry in millimetres using pure constants and basic arithmetic so `fabrication_readiness._parse_scad_parameters` parses cleanly.
- Kinematic preview controls `shutter_open_frac` (`0.0` = both 60-min fire shutters closed flush inside the `2400 x 2200 x 2700 mm` envelope, `1.0` = hinged fire shutters swung wide open) and `cartridge_pull_frac` (`0.0` = `1.80 m` thermal blade fully seated and mated inside the `600 mm` bay, `1.0` = blade extracted into the `1500 mm` clear aisle for `M-SERVE` side-approach pickup, automatically interlocking Bay 1's fire shutter open) allow clean kinematic previewing.
- Do not derive structural steel wall thicknesses, weld sizes, M12 bolt embedments, fire-stop clearances, or switchgear busbar spacing from this visualization model.

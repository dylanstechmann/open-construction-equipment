<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Laundry and utility room assembly

[Open the room replay](acms-workcell.html#room-assembly) · [Open the dimensioned OpenSCAD model](../projects/acms01/cad/room-assembly.scad) · [Download the Blender-importable GLB](room-assembly.glb)

An AI-assisted ACMS-01 concept study follows one prefabricated room from a prepared slab and staged kits to commissioning and a gallery-side repair. The room has a finished floor and lining, a laundry appliance and sink envelope, and a separate entrance. The service gallery gives the resident crawler its own approach, opening, and extraction route.

![Blender cutaway of the finished utility room with the crawler holding a water cartridge in the service gallery](room-assembly-preview.jpg)

The render shows the nominal `cartridge-withdrawn` event at zero-based step 34. The green cartridge rests on the crawler's fork. The room finishes are in place and the view hides the overhead cassette. The full cassette is part of the exported solid envelope.

## Sequence and checks

1. The survey proxy establishes the slab datum. An OCE-CTL-01 carrier proxy delivers the serialized structural, utility, and finish kits. The coordinator records receipts at the handoff fixture and the carrier clears the shared work zone.
2. The gantry places locating rails, wall cassettes, and the overhead cassette. A separate connector tool installs the electrical route to the receptacle, the drain from the sink waste to the gallery, the water line from the gallery isolator to the sink feed, and the ventilation route to the room grille. The directed port records distinguish these four routes. The connector seats the first water cartridge and records a simulated inspection for each branch.
3. Before placing the finish kit, the controller checks the proposed geometry against the unloaded approach, docking turn, fork stroke, loaded withdrawal, return turn, and exit. After installation it repeats the check against the as-built model. Commissioning requires both checks and all four branch verifications.
4. A simulated condition signal requests service. The crawler isolates the water-supply branch, withdraws WATER-001, leaves it at the returns fixture, and collects WATER-002. Water returns after the replacement verifies and the crawler clears the gallery. Drainage, electricity, and ventilation stay online during this cycle.

| Scenario | Result in the model |
|---|---|
| Assemble, commission, and service | The delivered kits stay traceable through placement. The finish closes, the room commissions, and the crawler replaces the water cartridge with the room intact. |
| Cassette seat retry | The first locating observation is 40 mm off against a 20 mm limit. The gantry holds the kit above its seats, then uses a fresh observation and a checked placement. |
| Failed branch inspection | The water path is connected and its simulated supply integrity observation is missing. Water remains inactive and the room stops before closure. |
| Finish blocks service access | The proposed cover flange clips the loaded return turn. The flange stays at the handoff fixture while the replay marks the limiting test pose. |
| Failed replacement verification | WATER-002 is seated. Missing connection confirmation leaves the branch isolated and the room finishes intact. |

## Geometry and equipment assumptions

The modeled room footprint is 3.8 m × 2.76 m. The gallery is 1.6 m wide. The water bay's opening is 660 mm × 440 mm and the fork travels 660 mm. These are synthetic geometry inputs. The solver represents the equipment, tools, cassette kits, and surrounding parts as boxes. It requires a 20 mm swept clearance except at the modeled mating and support surfaces. The accepted model views, dimensioned footprint and section, and holds all derive from one trace.

The study represents a selected room section and one ventilation path. Survey, material staging, long handling moves to the placement approach, fixture exchange, and connector actuation are discrete events. The final placements and service moves have checked paths. Fluid flow, electrical behavior, structural loads, full enclosure performance, equipment dynamics, and physical inspections are outside this model. The inspections use synthetic observations. The model gives the utility branches and the repair sequence explicit interfaces, while the equipment box sizes remain assumptions.

The live OCE baseline informs the carrier role and custody boundary (ACMS-IF-006). The workcell's existing reservation and clearance code supplies the simulated handling rules. The permanent gallery and cartridge bay follow the access and interface questions in ACMS-IF-011, IF-012, and IF-015. Commissioning and returns relate to ACMS-IF-025 and IF-028. See the [OCE interface document](../hardware/ctl01/interface-control.md), [ACMS interface register](../projects/acms01/system/interface-register.csv), [served-shell sequence](../projects/acms01/deep-dives/02-building-product-architecture.md), and [service-bay study](acms-service-bay.md).

## Replay and export

Use **Jump to event** in [acms-workcell.html#room-assembly](acms-workcell.html#room-assembly) to go to installation, closure, and repair. Use **Motion preview** to inspect a checked move. During a hold, the solid parts show the last recorded pose and the dashed line marks the attempted limiting pose.

Run these commands from the OCE repository root (source checkout required; `acms-workcell` exits `2` in wheels). Each `--step` is a zero-based frame index and defaults to the final frame. The room (`material-to-mansion/room-assembly/1`) and service-bay (`material-to-mansion/service-bay/1`) traces both load in the Godot project.

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --study room-assembly --scenario nominal \
  --step 34 --glb docs/room-assembly.glb > /tmp/room-assembly.json
PYTHONPATH=src python3 -m open_construction_equipment acms-workcell --study room-assembly --scenario nominal \
  --step 34 --scad projects/acms01/cad/room-assembly.scad > /dev/null

godot --path projects/acms01/viewers/godot -- --trace /tmp/room-assembly.json
godot --headless --path projects/acms01/viewers/godot -- --trace /tmp/room-assembly.json --check

blender --background --python tools/acms_render_room_cutaway.py -- \
  docs/room-assembly.glb docs/room-assembly-preview.jpg
```

In OpenSCAD, use **Assembly** for solid envelopes in millimetres and **Dimensions** for the room and gallery footprint, opening dimensions, and tool stroke. The GLB supplies named meshes in glTF coordinates. The Python CLI and offline page generate directly from the model. Godot, Blender, and OpenSCAD are optional viewers.

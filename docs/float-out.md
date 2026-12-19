<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Building-dock float-out and quay handoff

[Open the offline float-out study](build-plan.html#float-out) · [Dock handling replay](dock-handling.md) · [Steel receipts](steel-flow.md)

**AI-assisted hobby study, owner review pending.** This compares two fictional wall-sided hulls in rectangular building docks. It checks the planned weight, block support reactions, initial stability, draft, sill clearance and synthetic receipts. The fixtures group the rest of each fictional vessel's weight separately from the modeled blocks. They supply no weight or stability evidence for the yacht and cruise references in the yard scale screen.

## What changes the result

| Reference case | Yacht example | Cruise example |
|---|---:|---:|
| Modeled mass | 4,585.95 t | 70,329.33 t |
| Level draft | 3.741 m | 6.727 m |
| Deepest corner with trim and heel | 3.915 m | 6.749 m |
| Corrected initial GM | 0.998 m | 2.309 m |
| Sill clearance | 0.785 m | 1.351 m |
| Modeled water added to dock | 10,556 m³ | 114,685 m³ |
| Fill time at fictional net rate | 5.03 h | 7.91 h |

Both reference cases acknowledge a synthetic quay handoff after the listed blocks and seams complete. There is **no physical float-out or stability release**.

In the wide-tank cases the same water occupies one slack tank spanning the combined breadth of the two narrow tanks. Its longitudinal and vertical centre and total mass stay the same. The free-surface correction to transverse GM increases fourfold. Corrected initial GM falls to 0.323 m in the yacht example and 0.220 m in the cruise example. Both miss their fictional thresholds before an afloat receipt is evaluated.

In the shallow-sill yacht example, checking 3.741 m level draft against a 4.34 m sill would give about 0.599 m of clearance. The deepest-corner estimate gives 0.425 m, below the fictional 0.50 m minimum. The afloat receipt still matches. The quay handoff is held and its receipt stays unreached. The cruise case shows the same distinction with a 7.23 m sill and 0.481 m modeled clearance.

## Run a connected example

```sh
oce build-plan --project cruise \
  --block-plan examples/shipyard/synthetic-cruise-blocks.json \
  --dock-handling examples/shipyard/synthetic-cruise-handling.json \
  --float-out-case examples/shipyard/synthetic-cruise-float-out.json \
  --steel-flow examples/supply/synthetic-steel-flow.json \
  --output-dir builds/float-out/cruise
```

Use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce` from the source checkout. The equivalent yacht examples use `--project yacht` and the three yacht files. The result is in `details.floatOut`. It reports the weight basis, each supported water level reached by the screen, the afloat calculation and the receipt state. The offline study uses the selected hull block scenario, so an unresolved gantry release or seam stops before the water levels are evaluated.

Every placement names the block revision and handling load digest and supplies the block origin on the modeled hull. The program adds the original block-relative centre to that origin. Rigging and transport masses do not enter the ship weight. The rest-of-hull group entries exclude the modeled block masses and ballast. There is no claim about displacement or centre accuracy for an actual ship.

## Assumptions and equipment

| Model input or observation | Equipment and evidence the actual design would need |
|---|---|
| Hull sections, listed block placements and other installed mass | Revisioned hull offsets, weight and centre register, verified installation and tank records |
| Dry and level-on-blocks loading | Reviewed cradle plan, support-group load measurements, dock foundation and longitudinal hull-strength review |
| Dock flooding and dewatering | Isolatable dock gates and valves, pump or gravity-flow assessment, independent level survey, emergency control and tide observations |
| Ballast and free surface | Tank geometry, sounding and density instruments, ballast pumps and isolation valves, independent inventory |
| Afloat and exit check | Draft and heel observations, surveyed sill and route, depth and water-level uncertainty, conditions for tow and quay receipt |
| Hull and boundary release | Complete watertight boundary register, agreed inspections, naval-architecture, dockmaster, class and flag review |

The level support model treats a constant-breadth band as a vertical-sided rectangular waterplane above a shared flat keel. The declared dock water level is measured from the model floor. Before lift-off the supported hull's immersed height is the water level minus the height of the block tops, with zero immersion below that point. Two support groups take the difference between weight and buoyancy. Their longitudinal reactions balance the remaining first moment. A separate check holds if the residual transverse resultant leaves the support footprint. This is a group reaction model with no pressure distribution per individual support.

The supported checkpoints rise from a dry basin. The model adds the volume of the empty rectangular dock below each water level, subtracts the submerged hull volume, and divides the final water requirement by a supplied net rate. That estimate excludes initial retained water, tide, gate head, stage waits, pump efficiency and emergency dewatering load. The transition between the last modeled level-supported state and full flotation stays open for separate review, including one-end support and cradle release.

### Initial stability and draft

The level draft divides displacement volume by the summed waterplane area. The level centre of buoyancy is half this draft above the model keel. The program adds waterplane inertia divided by displacement volume and subtracts the vertical centre of gravity to estimate initial metacentric height. Partially filled rectangular tanks reduce initial GM by liquid density times the free-surface inertia, divided by vessel mass. The analogous longitudinal correction enters the trim calculation. The model applies these small-angle corrections to every nonempty, nonfull tank and checks whether inclination would make the free surface meet the top or bottom. It assumes independent tanks with axes parallel to the hull. Exactly full and exactly empty tanks have no modeled free surface.

The longitudinal offset from the flotation centre divided by initial longitudinal GM gives the trim slope. Transverse centre offset divided by corrected initial transverse GM gives the heel slope. Local drafts follow this plane over each rectangular section. The code checks the lowest and highest corner drafts, freeboard, clearance over support tops, and the deepest corner against the separately supplied sill depth. The approximation stops on dry corners, immersion beyond the modeled hull, excessive angles or unresolved restoring margins. It supplies no large-angle righting arms, opening immersion checks, damage cases, squat or waterway approval.

### Receipt order

The weight and boundary records are checked before flooding. A missing block transfer, setdown, release or seam keeps the sequence at preflight. A known equipment omission propagates from the project route. Passing the waterborne screen still requires a matching afloat record before the separate quay check. An inadequate sill or missing tug holds the quay stage while preserving the simulated afloat status. Later receipts have no effect on an earlier hold. Records match project, revision and role. The case fixtures synthesize them for each tested revision. Update the revision and review these inputs when changing the modeled condition. The replay has no physical control connection or automatic restart.

The IMO intact stability code discusses both initial GM and the righting-lever curve, including free-surface correction. IMO also treats subdivision and damage stability separately. OSHA's shipyard material distinguishes building-dock flooding and the transition between buoyancy and block support. These sources, consulted on 2026-12-18, define topics requiring qualified review. The example thresholds in this repository are fictional. [IMO 2008 Intact Stability Code, Part B §3.1](https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MSCResolutions/MSC.267%2885%29.pdf#page=39) · [IMO ship design and stability](https://www.imo.org/en/ourwork/safety/pages/shipdesignandstability-default.aspx) · [OSHA dry docking and launching](https://www.osha.gov/ship-building-repair/dry-docking)

[Model source](../src/open_construction_equipment/float_out.py) · [Regression tests](../tests/test_float_out.py)

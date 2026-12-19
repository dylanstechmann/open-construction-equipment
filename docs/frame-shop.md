<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Steel stock and storey kits

[Open the offline frame shop](build-plan.html#frame-shop) · [Source steel](steel-flow.md) · [Foundation monitoring](mansion-ground.md)

**AI-assisted hobby study. Owner review pending.** The case uses 18 fictional members across three storey kits. It links the planner's ore or scrap profile order to bar-level cuts, member inspections and a staged site replay. The member sizes, fits, times and stock masses are scenario inputs. A whole-building bill of materials and an engineered frame design remain open.

| Scenario | Shop outcome | Site outcome in replay |
|---|---|---|
| Matched evidence | 9 bars opened, 18 members inspected | 3 storeys placed and reviewed |
| One storey 2 inspection missing | The affected member is quarantined. Other cuts and inspections finish | Storey 1 reviewed. Storey 2 holds before placement |
| Saw infeed limited to 6,000 mm | Only storey 1 and 2 kits can be cut from the compatible stock on hand | Storeys 1 and 2 reviewed. Storey 3 holds before placement |
| Differential movement uncertain at storey 2 | All 3 kits can be inspected | Storey 2 is placed. Its review holds, keeping storey 3 unplaced |

The matched case opens 2,025 kg of stock. Issuing the shortest eligible fresh bar for every member would issue 3,672 kg with unlimited stock at each allowed length. The 1,647 kg difference measures stock issued in this comparison. The opened bars produce 1,789.2 kg of pieces and about 211.9 kg of reusable tails. The ledger also tracks scrap tails, saw kerf, trim and uncut stock. Purchasing terms, salvage value, tooling, energy, labor, transport and site costs require separate inputs.

## Reproduce

Run from the repository root. For a source checkout, use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce`.

```sh
oce build-plan --project mansion --site-case A \
  --foundation examples/mansion/synthetic-foundation.json \
  --ground-case examples/mansion/synthetic-ground-matched.json \
  --steel-flow examples/supply/synthetic-steel-flow.json \
  --concrete-flow examples/concrete/synthetic-mansion.json \
  --frame-shop examples/mansion/synthetic-frame-shop.json \
  --output-dir builds/frame-shop --json
```

The result is under `details.frameShop`. Change the ground file to `synthetic-ground.json` for the movement hold. Try `--without FRAME-SAW` to hold fabrication or `--without FRAME-BRACE` to hold placement while keeping the shop replay. In the browser, the ground survey, steel, concrete and equipment controls also affect the frame comparison.

## Sourcing, design and equipment

| Stage | Equipment and inputs | What the planner checks |
|---|---|---|
| Mill and receiving | Ordered section families, a stock rack, transfer equipment and a heat or lot reader | The selected ore or scrap route has a usable `PROFILE` receipt. Local stock lots cite the matching profile and heat. The mass of locally accepted stock fits within the parent receipt. |
| Design | Reviewed structural model, connections, shop drawings, cut list and erection sequence | The fixture carries the drawing revision, section family, length, hole count and storey for every member. Structural sizing, fit-up, hole geometry and connections need separate design evidence. |
| Saw and infeed | Powered rollers and stop, section saw, clamping, guarding and offcut handling | Each accepted bar fits the supplied length, section and mass envelope. Each opened bar consumes a single setup, end treatment and the needed separation cuts. |
| Drill and inspection | Section drill, datum verification, marking reader, gauges and quarantine rack | Members with holes fit the drill input. The synthetic inspection binds member, revision, profile and steel heat. It checks length against the example tolerance and compares hole count. |
| Kit transfer and erection | Storey racks, flatbed or yard carrier, crane and rigging, temporary bracing and connection access | Delivery cites the exact kit. Placement depends on the foundation concrete replay and monitoring baseline. The next storey waits for both connection and movement checks. |

A native saw-line interface is the equipment concept. The planner expects stock identity, feed position, clamp status and protective state. Inspection and site release remain assigned to qualified specialists. An unresolved protective stop requires review and there is no automatic restart. The independent protection boundary applies to both native machine control and any humanoid assistance. [Safety and simulation decision](decisions/ADR-0002-independent-safety-and-simulation.md)

Commercial beam lines show how sawing, drilling, marking and powered transfers can be combined. Layout and process order vary by workpiece and throughput. OSHA's steel erection rule addresses stability during erection and competent-person oversight of temporary plumbing-up equipment where applicable. References consulted 2026-12-18. [Voortman beam line examples](https://www.voortman.net/en/knowledge-base/designing-beam-line-layout-data-driven-approach) · [OSHA steel assembly requirements](https://www.osha.gov/laws-regs/regulations/standardnumber/1926/1926.754)

## Allocation and custody

The allocator minimizes opened bar length within each profile family, then the number of opened bars. It searches across requested storeys so a flexible member can share a bar without consuming stock needed by a less flexible member. Two end trims come out of each opened bar. A member ending exactly at the prepared end uses that face without another separation kerf. All other members consume their separation kerf. Remnants at or above the input threshold stay in reusable inventory. Each profile ledger closes against incoming stock length using its declared line mass.

If the full cut list cannot be placed, the planner reports the complete prefix of storey cut lists it found and the next held prefix. The search has a fixed node budget per profile and trial. It distinguishes proven infeasibility from an unresolved search, and a feasible result from a proven minimum. Timings describe one saw, one drill and one inspection station. Each bar waits for both the mill receipt and its local arrival. Kit readiness uses the latest inspection of its members. The site results give order and custody, with site durations and crane loading still open.

A missing, mismatched or rejected inspection quarantines that member, and its length stays in the ledger. Site delivery and connection records bind the exact member set, storey, role and revision. Previously recorded work remains visible when a later review holds. The [ground study](mansion-ground.md) still requires project-specific investigation and monitoring before any real loading. The fixture leaves welding, coatings, decking, anchor hardware and full structural, rigging and protective-system review outside this comparison.

[Planner module](../src/open_construction_equipment/frame_shop.py) · [Allocation search](../src/open_construction_equipment/frame_cuts.py) · [Regression tests](../tests/test_frame_shop.py)

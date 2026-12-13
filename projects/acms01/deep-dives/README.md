<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 deep dives

Historical originals: each answers one core question against the [fixed brief](../BRIEF.md). A dive that strayed from the intent failed even if technically sound. Current truth is [architecture-v1.md](../system/architecture-v1.md); the five-question record for each dive is its paired goal check.

Read the [project reading order](../README.md#reading-order) first. A dive is `complete` when its original analysis and paired goal check exist; `complete` is a document state, not review or evidence.

| # | Deep dive | Core question | Status | Goal check |
|---|---|---|---|---|
| 01 | [State of the art and precedent](01-state-of-the-art-and-precedent.md) | What has actually been automated, and where did it fail? | complete | [DD01](../goal-checks/DD01.md) |
| 02 | [Building product architecture](02-building-product-architecture.md) | What must a building look like for machines to build and maintain it? | complete | [DD02](../goal-checks/DD02.md) |
| 03 | [Materials, processing, and logistics](03-materials-processing-and-logistics.md) | What material and supply chain can close the loop? | complete | [DD03](../goal-checks/DD03.md) |
| 04 | [Construction machine suite and site process](04-construction-machine-suite-and-site-process.md) | Which machines, in what sequence, build a complete building? | complete | [DD04](../goal-checks/DD04.md) |
| 05 | [Systems integration and commissioning](05-systems-integration-and-commissioning.md) | How do services go in and get proven without hand trades? | complete | [DD05](../goal-checks/DD05.md) |
| 06 | [Autonomous maintenance and repair](06-autonomous-maintenance-and-repair.md) | How does a fleet inspect, service and repair for decades? | complete | [DD06](../goal-checks/DD06.md) |
| 07 | [Regulation, inspection, and liability](07-regulation-inspection-and-liability.md) | What evidence can make autonomous work acceptable? | complete | [DD07](../goal-checks/DD07.md) |
| 08 | [Economics and the cost floor](08-economics-and-the-cost-floor.md) | What must cost become for mansion-like housing to be cheap? | complete | [DD08](../goal-checks/DD08.md) |
| 09 | [Fleet autonomy, digital twin, and coordination](09-fleet-autonomy-digital-twin-and-coordination.md) | What control architecture keeps machines correct and coordinated? | complete | [DD09](../goal-checks/DD09.md) |

## Rules

- One file per row, named `NN-slug.md`, following [templates/deep-dive.md](../templates/deep-dive.md).
- Each dive is written by one independent agent and ends with a pointer to its goal check, not a duplicated table.
- Current dive status values are `planned`, `drafting`, `review`, and `complete`; all nine rows are `complete` historical originals.
- Conclusions cite the brief section they serve. Current corrections go in a dated errata line, not a silent rewrite.
- Every dive links forward to its goal check; every goal check links back here.

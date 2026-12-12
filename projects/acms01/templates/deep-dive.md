<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Deep dive NN — title

> Status block: AI-authored, concept-only. Source brief: [BRIEF.md](../BRIEF.md), revision 2026-12-10, unedited. Written by one independent agent that did not consult other deep dives. No claim below is validated or released.

## 1. Scope and question

State the one core question. Say what is in scope and what is explicitly excluded.

## 2. Inherited constraints

List constraints carried from BRIEF.md, OCE-CTL-01, and BUNKER-01. Label each `target`, `assumption`, or `TBD`; delete inherited items that do not bind. Every inherited machine value copied into a dive (mass, capacity, voltage, energy, speed, quick-attach and test-port geometry) cites its canonical OCE source ID: `hardware/ctl01/design-inputs.json` (`DI-*`), `hardware/ctl01/interface-control.md` (`IF-*`), or an ADR ID.

## 3. Labeled assumptions

Numbered `AS-01` onward. Each must be concrete, falsifiable, and labeled `assumption` or `target`.

## 4. Analysis

Decompose the question. Use tables, explicit quantities, SI units, and stable IDs such as `DD02-ITEM-003`. Separate fact from inference.

## 5. Candidate design or process

One coherent candidate, not a menu. State sequence, interfaces, and what it replaces.

## 6. Interfaces and dependencies

Stable IDs for interfaces and dependencies on machines, materials, energy, data, and other deep dives. Mark `TBD` where unknown.

## 7. Failure modes and mitigations

Table of failure mode, detection, mitigation, and residual risk. Include maintenance-fleet failures, not only construction failures.

## 8. Open questions and TBDs

Numbered `OQ-01` onward with the evidence that would close each one.

## 9. Goal check

Do not duplicate the five-question table here. Write `goal-checks/DDnn.md` from [goal-check.md](goal-check.md) as the single full record, link it from this section, and repeat only the current verdict. The short form is:

```md
## 9. Goal check

The full five-question record, evidence and drift findings live in the paired [goal check](../goal-checks/DDnn.md). Verdict: `INTEGRATED WITH UNRESOLVED DRIFT`. This section is a pointer only; the goal check is the single maintained five-question record.
```

The goal check answers, as Met / Partly / Not met with evidence, whether the candidate delivers complete buildings; integrates services during the build; keeps maintenance autonomous and non-destructive; handles variability; and preserves cheap, high-quality, mansion-like housing.

## 10. Sources

Primary or official sources with access dates. Mark any unsourced figure as AI-authored. Never invent a reference.

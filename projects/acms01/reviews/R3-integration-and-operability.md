<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# R3 - Integration, economics, and operability review

> **HISTORICAL ORIGINAL - an AI review of the then-current corpus.** Findings stay as written; current dispositions are owned only by [review-resolution.md](../system/review-resolution.md).

## Status

AI-authored review, concept-only, unvalidated. Role: integration, economics, operability. Branch `agy/acms01-wave1`, commit `1c019a5`, 2026-12-10. Read: `BRIEF.md`, `system/*`, nine deep dives, nine goal checks. Independence: no sight of other reviewers or findings. Question: do the five stages connect into one operable system at the stated cost, throughput, and closure, and does the ownership model work? No other edits.

## Findings

**R3-01 BLOCKER.** `architecture-v0.md:117,127` price 100 machine-hours per house (DD08-CA-02); the site plan it integrates totals 206 (`04-...md:55`). At 206 h, machine sets double from 23.8 to about 49 per 1,000 homes/year and capital service rises from 5.7% to about 11.7% of construction cost, tripping the P2 stop at 8% (`:164`). Failure: the cost prices half the labor it claims and P2 fails by construction. Change: one hour figure, recompute DD08-ITEM-004/007, restate.

**R3-02 BLOCKER.** `08-...md:102` prices fleet capital at USD 261/house, identical for 150 and 600 m2, so it is not m2-scaled. DD06's per-5,000 m2 fleet is two 150 kg crawlers, a climber, a pipe crawler, two rail arms, a drone, depot, docks, and a sensor per two cassettes (`06-...md:39,49`). A defensible BOM is USD 0.5-1M per 5,000 m2; a 150 m2 house carries 15-30x the line. Failure: the all-in rests on a fleet two orders low. Change: m2-scaled BOM per cluster, 7-year renewal.

**R3-03 BLOCKER.** Printed walls have no concrete supply between S3 and S4. `:58` lists S4 inputs as kits, cassettes, cartridges, datum and `:115` delivers cement in FIBCs, but MC-01..10 (`04-...md:64-72`) contain no batcher, mixer, or pump; infill is "pumped" unspecified. Failure: the bulk chain stops at the gate. Change: batch/pump class with silo, water, power, washout interfaces and a register row.

**R3-04 BLOCKER.** Q2 sets RSS <= 12 mm "before seal" (`:39`) and `:162` stops P0 above 12 mm twice, but DD04's own RSS is 13.7 mm, closed only behind a 20 mm gasket (`04-...md:134`). Failure: P0 fails by design or waives its attribute. Change: threshold at the accepted joint after gasket closure, or restack below 12 mm.

**R3-05 BLOCKER.** The 12% service premium is adopted (`:45,64`) and made an owner decision (`:151`; OD-01/OD-12) but appears in no cost line; synthesis admits the loop is open (`synthesis-log.md:44`). On 143,000 material it is about +17,000 and +8 all-in points. Failure: the owner "accepts" an unpriced premium. Change: price into BOM and land, restate, make it a G2 exit number.

**R3-06 MAJOR.** `:127` mixes economies: reference model is utility-owned, but the stack is an owner's (property tax and insurance on the resident, `08-...md:111-112`) at utility 5.5% finance (`08-...md:29`). No gate carries finance or offtake, though P2 needs 97.2M capex (`08-...md:163`) and 1,000 orders. Failure: nobody signs for money or demand. Change: pick the model, split columns, add a finance/offtake gate before G1.

**R3-07 MAJOR.** Upkeep barely moves: 37 USD/m2-year (`08-...md:110`) against conventional 39.4 (177,450/30/150, `:83`), although the conventional line halves DD08's own Bankrate 11,171 (`:266`). Failure: 85% autonomy buys 6%, so the case is asserted. Change: reconcile the baseline and report USD/year at 60/85/97% autonomy.

**R3-08 MAJOR.** S5 seams are absent from the register: one row (I015) for ten access requirements (`06-...md:92-101`), no waste cartridge (ACC-010), refurbishment (sealed shells, `02-...md:84`), or spares (`06-IF-007`). Failure: the defining stage is a diagram. Change: add access, waste, spares, refurb rows; map I015 to ACC-001..010.

**R3-09 MAJOR.** No industrial base: `:113-119` says what moves, not who builds the 12-machine set, seven cartridge classes, six coupler families, or the fleet. OD-11 covers coupler approval only; no second source, lead time, or qualification. Failure: P0 and G3 need bespoke hardware with no supplier. Change: supplier/qualification plan, rent/buy for P0, second source.

**R3-10 MAJOR.** Power conflicts: I020 assumes 100 kVA (`interface-register.csv:21`; `04-...md:34`), the house service alone is 200 A/48 kVA (`05-...md:32`), MC-10 is 120 kVA (`04-...md:72`), a mansion 400 A. Gap audit C-11 stays unresolved. Failure: undersized service and buffer. Change: combined load per variant.

**R3-11 MAJOR.** P0 cannot be first evidence. `:162` makes P0 a house, but P0 has no S5 artifact, and synthesis says no gate above G0 is honest until DD10/11/13 report (`synthesis-log.md:57`) — the coupler bench and mock bay do not exist. The first 90 days are those, not a dwelling. Failure: P0 precedes its prerequisites and tests no maintenance. Change: insert P-1 (bench, one bay, 100-passage proxy, timed swap); add dock/sensor install to P0.

**R3-12 MAJOR.** CA-01..03 (`:127`) appear in no gate row (`:147-156`); CA-03 is only implied by G7. Failure: the falsifiers have no signer or date. Change: bind each CA to gate, signer, and artifact.

**R3-13 MINOR.** K05 <2% (`:180`) against a P1 stop at 8% (`:163`) has no disposition rule; K02 is stage-unscoped; K06/K07 lack meters. Change: scope by phase, one instrument each.

**R3-14 MINOR.** Spares have no home: ten percent cassette spares (`02-...md:90`, about 60 m2 of panels) and 12 months of wear parts (`06-...md:35`) against a 0.6 m2/house depot share (`:99`). Change: size a cluster store and central refurb shop.

**R3-15 MINOR.** "1.7-to-four-fold cut" (`:125`) does not reproduce: hard is 270,000/209,471 = 1.29x; the mansion 25% (`08-...md:137`) has no denominator. Change: give multiplier and base.

**R3-16 MINOR.** Nine of 20 register rows are TBD or assumption (I003, I004, I012-I014, I017-I020); the reject return leg is prose only (`:119`; DD03-STEP-08). Change: add a return row and date each TBD.

## Clean

- Floor honesty: the materials-plus-energy phrase is declared unmet and multiples stated (3.5x/11.7x; 2.4x/8.0x, `:125`).
- Buffers, custody, and return leg are named at the material seams (five-day stock, two-day buffer, DD09-COORD-002).
- G1-G7 carry exit evidence and a blocked human decision; G0 sits with the owner.
- The four residual trades are named gates, not hidden exclusions.
- Volume cases and kiln/rail/copper limits are ranked.

## Verdict

**REVISE.** Seams are prose, not interfaces, and the cost cannot be financed or staffed: machine hours are half the site plan, fleet capex is orders low, the premium is unpriced, and no actor owns capex or supply. Fix R3-01 to R3-12 before any gate above G0.

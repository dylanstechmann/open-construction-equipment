<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# ACMS-01 KPI measurement protocol

**Status:** AI-authored, concept-only, 2026-12-11. No KPI has been measured. Every number below is a `target`, an `assumption`, or an arithmetic pin, never `measured`. Architecture v1 section 12 owns the cost definitions; this file owns how K01 and K02 are measured. Nothing here is a certification or a released method.

## 1. Rule

Construction and whole-life are reported together. A construction multiple without its whole-life pair is not a report. The floor is pinned at USD 59,905 (2026 USD); it moves only by an owner decision recorded in the OD table. No column mixes owner finance with utility finance and property tax.

## 2. K01 Construction multiple over floor

**Formula:** K01 = construction phase numerator / USD 59,905.

**Scope:** one house, one phase, P0-P4. The phase numerator and hard definition are fixed in architecture v1 section 12; hard is USD 189,557 at 132 m2 net.

**Data sources:** audited BOM, invoices, time study, and machine and factory capital service. No estimate is accepted where an invoice exists.

**Measurement point:** phase handover, before occupancy, with the as-built quantity record.

**Independent auditor:** a cost auditor who did not build the phase. The CAX may witness but does not certify its own scope.

**Report and retention:** numerator, floor, multiple, and the hard memo (USD 189,557; 70.2% of conventional hard). Both finance columns are printed where both are run. Report is retained 10 years minimum with raw invoices.

## 3. K02 Whole-life multiple over floor

**Formula:** K02 = all-in whole-life ledger / USD 59,905, at 30 years and at 60 years.

**Scope:** P1-P4, one house class, owner and utility paths separately. The 60-year case is reported with the 30-year case, never alone.

**Data sources:** the whole-life ledger: operating base, refits, fleet capital service, major repairs, interest, and phase. Architecture v1 section 12 carries the printed owner ledger; the utility column adds the same corrections to its own base and carries no property tax.

**Measurement point:** annual review graph and every gate from ACMS-G3.

**Independent auditor:** the K01 rule, plus the insurer for the repair and fleet lines.

**Report and retention:** both horizons, percent of conventional, gap to floor, and per net m2. Report is retained 10 years minimum.

## 4. Baselines and pins

Floor 59,905. Premium floor 66,349. Fuller floor 94,254. Conventional 30-year 1,307,708 and 60-year 1,764,847. Conventional hard 270,000. The household class is 132 m2 net. Baselines are synthetic until an audited comparator exists.

## 5. Disposition

A miss up to and including 10% is corrective: written cause and a dated action. A miss greater than 10% holds the phase. A rise from the prior phase holds even inside 10%. Two consecutive misses at the same KPI stop the programme until the owner re-baselines. The stop is reported with the ledger, not with prose.

## 6. Linked KPIs

K03 human hours per net m2 and K04 interventions per 100 tasks are defined in architecture v1 section 10 with phase caps and budgets. K12 evidence coverage is 100% of tasks on the hash chain; a task without a record is not a completed task.

## 7. Current state

No measurement exists. The only figures are the v1 section 12 arithmetic: K01 4.02 against target 4.0, and K02 19.3 over 30 years, falling. Both are arithmetic values, not measurements.

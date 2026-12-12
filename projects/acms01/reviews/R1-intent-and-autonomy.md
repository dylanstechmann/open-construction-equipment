<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# R1 - Intent fidelity and autonomy realism

> **HISTORICAL ORIGINAL - an AI review of the then-current corpus.** Findings stay as written; current dispositions are owned only by [review-resolution.md](../system/review-resolution.md).

**Status:** AI-authored adversarial review, concept-only, unreviewed, 2026-12-10. Branch `agy/acms01-wave1`, tree `1c019a5`.
**Independence:** written without seeing other reviewers or their findings; no author or integrator consulted.
**Inputs read:** `BRIEF.md`; `system/architecture-v0.md`; `system/gap-audit-v0.md`; all nine `deep-dives/*.md`; all nine `goal-checks/DD*.md`; `README.md`; `reviews/README.md`; `system/interface-register.csv`.

## Findings

**R1-01 BLOCKER** `system/architecture-v0.md:58`; `deep-dives/04-construction-machine-suite-and-site-process.md:52`; `BRIEF.md:35`
**Failure:** S4's declared outputs are "shell, envelope, systems, as-built and acceptance package". "Finish" never appears in the architecture, and DD04-S-09 interior finishing is not carried. Kitchen, sanitaryware, joinery, decoration and finish class have no stage, machine or exit; the sequence ends at a served shell.
**Change:** add a fit-out stage with machine content, a finish class per variant, and a completion exit (finish, clean, certificate of occupancy, handover).

**R1-02 BLOCKER** `architecture-v0.md:60,103,83,156`; `BRIEF.md:29`
**Failure:** Four trades stay permanently human with no frequency, hours, response time, closure rate or cost per trade. Line 83 prices them as one lump (13.5 USD/m2-yr); G7 only makes the owner "accept residual trades". The kind is defensible for structural repair; the unquantified lump is not, and the brief says such a building has missed the goal.
**Change:** per-trade table (frequency, robot preparation hours, specialist hours, response/closure, signer), each classified swap, signature or irreducible, with a bound such as <=1 visit/5 years and <=8 h.

**R1-03 BLOCKER** `architecture-v0.md:178,162-166,154`
**Failure:** K02 counts autonomous share of *machine*-hours, so human hours leave the denominator and 85% is satisfiable while humans outnumber machine-hours (gap audit section 7). No phase retires supervision: P0 allows human hookup, P1 needs only 50%, P2-P4 set no autonomy criterion, and G5 is a two-machine trial attached to no phase.
**Change:** publish human-hours/m2 and interventions per 100 tasks per phase, cap them at P0/P1, require one unsupervised house before P2, and attach G5 to a phase exit.

**R1-04 BLOCKER** `architecture-v0.md:45,176,163,125`
**Failure:** The governing criterion is Q8/K01 "<=50% of conventional", not the brief's "bulk materials plus energy". The floor is computed once in prose, but no KPI or gate uses it; P1's only cost stop is 70% and P2-P4 have none. A milestone has replaced the goal, and the failing 54% house is never gated.
**Change:** make the multiple over the materials-plus-energy floor the governing KPI and a phase exit, keep 50% as a milestone, and require the multiple to fall each phase.

**R1-05 MAJOR** `architecture-v0.md:123`; `deep-dives/08-economics-and-the-cost-floor.md:98-107`
**Failure:** Line 123 calls USD 209,471 "59% of conventional hard excluding land and overhead", but 209,471 includes land 21,105, permits 15,000 and 8% overhead 12,842; 209,471/270,000 = 77.6%. The 59% comes from an unprinted 160,525 subset that retains transport and carry. The ratio is not auditable.
**Change:** print the hard numerator, define "hard" once, correct the sentence.

**R1-06 MAJOR** `architecture-v0.md:64,211,243,82`; `deep-dives/08-economics-and-the-cost-floor.md:98-107`
**Failure:** A 12% MSL premium is fixed in the platform and accepted as an owner decision, but DD08's BOM and cost exclude it. As the 12% is of gross area, a "150 m2 house" is about 132 m2 habitable. V1 is simultaneously 150-240 m2, "1, 2 after G2", and a 150 m2 single-storey cost case in no matrix row. Space is overstated and cost understated.
**Change:** define net versus gross, state areas net, cost the premium, give DD02 sole ownership of V1 geometry.

**R1-07 MAJOR** `architecture-v0.md:99`; `deep-dives/08-economics-and-the-cost-floor.md:102`
**Failure:** The architecture adopts DD06's fleet density (six machines plus a drone per two 5,000 m2), but the model carries 261 USD/house of fleet capital. At $50-150k per unit that density is $10-30k per house, or $1-3k/yr annuitised; 261 is roughly an order of magnitude low.
**Change:** bottom-up fleet capex, life and per-house allocation, reconciled to the DD06 density.

**R1-08 MAJOR** `architecture-v0.md:46-48,81,95,225`
**Failure:** Quality is Q9-Q11 only. 32 dB Rw between dwellings is below the ~45 dB DnT,w+Ctr code-level party wall; impact sound is absent; no fire rating exists between dwellings (only MSL and battery, line 95); no finish class; durability is a 100-year target with only a future test program. Mansion quality remains dimensional.
**Change:** benchmark table with room schedule, finish class, party-wall fire and impact separation, durability test.

**R1-09 MAJOR** `architecture-v0.md:60`; `deep-dives/05-systems-integration-and-commissioning.md:31`; `architecture-v0.md:217`
**Failure:** Refrigerant is called permanently human although DD05-AS-04 keeps it in factory monoblocs and replaces brazing with quick-connects; gas is called permanent although gas is out of baseline (OD-06). The list overstates two trades and hides that only structural repair is irreducible.
**Change:** scope each residual, mark signature-only items, remove gas from the baseline list.

**R1-10 MAJOR** `architecture-v0.md:123,162-166,44,74-75`; `deep-dives/08-economics-and-the-cost-floor.md:119`
**Failure:** The 600 m2 mansion is the only case meeting the target (25%) and has neither a model nor a phase: DD08 prints one materials figure and no mansion baseline, P0-P4 never build V2, and DD08 omits V2's basement. Apartments and larger structures are one row each; Q7 stops at 1,000 m2, below V4.
**Change:** modelled V2 phase with basement; V4 unit plan, egress and cost before P3; V5 phase or explicit exclusion.

**R1-11 MAJOR** `architecture-v0.md:137,166`; `deep-dives/07-regulation-inspection-and-liability.md:60`; `deep-dives/02-building-product-architecture.md:124`
**Failure:** The only bunker legal analysis is a 12 m2 enclosure; P4 builds 600 m2. P4's exit proves drainage, waterproofing and non-entry inspection but not egress or the occupancy trigger, which DD02 leaves TBD. P4 can pass and leave a sealed box no one may lawfully enter.
**Change:** rerun DD07 at 600 m2 before P4; add egress, ventilation and certificate of occupancy to the exit.

**R1-12 MAJOR** `architecture-v0.md:81,125,243`
**Failure:** Fabric is 100-year but cost stops at 30 with plant refits and life beyond 30 TBD. "Stays that way for its life" is evidenced for under a third of the life.
**Change:** a 100-year whole-life cost with refit cycles, or restate the claim to 30 years.

## Clean areas

- S4 runs pad to signed handover and names the certificate-of-occupancy signer; systems are built in, not retrofitted.
- Access-first is real: reachability precedes rooms and a missing SAC class blocks specification.
- The cost dive computes a floor, reports multiples and records its own miss.
- Degraded modes, LOTO and fallbacks are named per stage.
- The bunker stays explicitly non-habitable with a cumulative occupancy ladder.

## Verdict

**REVISE.**

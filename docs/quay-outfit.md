<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Accommodation modules and quay outfitting

[Open the offline quay outfitting study](build-plan.html#quay-outfit) · [Float-out and quay handoff](float-out.md) · [Dock handling replay](dock-handling.md)

**AI-assisted hobby study, owner review pending.** This links the wall-sided float-out weight and tank basis to shore-side accommodation module manufacturing, quay-crane lifting, onboard carrier movement, cumulative quay hydrostatics and step-by-step custody records. All envelopes, masses, routes, timings and limits are fictional. No stability, structural deck-loading, fire-division, crane-rigging, harbor-depth or trial authorization is claimed.

## What changes the result

| Reference case | Yacht example | Cruise example |
|---|---:|---:|
| Modules and factory cells | 4 custom joinery · 1 cell | 6 repeat cabins · 2 cells |
| Seated outfitting mass | 10,100 kg | 20,550 kg |
| Modeled vessel mass after seating | 4,596.05 t | 70,349.88 t |
| Completion in replay | 740 min | 970 min |
| Adding one factory cell | 650 min (-90 min) | 910 min (-60 min) |
| Final corrected initial GM | 0.992 m | 2.304 m |
| Final under-keel clearance | 0.677 m (4.60 m quay) | 1.049 m (7.80 m quay) |

Both reference cases complete simulated `FACTORY` through `BOUNDARY` and `FINAL_WEIGHT` checks with `trialAuthorized`, `stabilityVerified`, `physicalValidationPerformed` and `automaticRestart` held `false`.

- **Tighter corridor turn (`4,300 mm` yacht / `5,900 mm` cruise):** Module `U1` seats (`2,400 kg` yacht, `3,350 kg` cruise). Module `U2` holds before lifting (`ROUTE_TURN_ENVELOPE_2`) because rotating the module 90 degrees sweeps an integer-ceiling diagonal plus twice the clearance margin (`4,447 mm` yacht, `6,144 mm` cruise) wider than the turning square.
- **Shallower outfitting quay (`4.44 m` yacht / `7.555 m` cruise):** Earlier modules seat (`U1`–`U3`, `7,450 kg` yacht; `U1`–`U4`, `13,700 kg` cruise). The next module (`U4` yacht, `U5` cruise) holds before lifting because its transient outboard landing waypoint with carrier tare drops under-keel clearance below the input limit (`0.492 m` against `0.50 m` yacht; `0.800 m` — specifically `0.7998 m` — against `0.80 m` cruise), even though its final inboard slot without the carrier would have passed (`0.517 m` yacht, `0.802 m` cruise).
- **Crane release unconfirmed (`CRANE_CLEAR` missing on `U2`):** `U1` remains seated. `U2` and the deck carrier (`650 kg` yacht, `850 kg` cruise) are supported by the vessel at the landing waypoint, `quayCraneReservedFor` stays locked on `U2`, and `vesselCondition` includes both `U2` and the carrier.
- **Deck seating unconfirmed (`SEATED` missing on `U2`):** The quay crane clears, `U2` and the carrier stay accounted as supported by the vessel, `cargoSeated_kg` stays at `U1`, and `vesselCondition` becomes `null` because the module's onboard center of gravity is unconfirmed.

## Run a connected example

```sh
oce build-plan --project cruise \
  --block-plan examples/shipyard/synthetic-cruise-blocks.json \
  --dock-handling examples/shipyard/synthetic-cruise-handling.json \
  --float-out-case examples/shipyard/synthetic-cruise-float-out.json \
  --steel-flow examples/supply/synthetic-steel-flow.json \
  --quay-outfit examples/shipyard/synthetic-cruise-quay-outfit.json \
  --output-dir builds/quay-outfit/cruise
```

Use `PYTHONPATH=src python3 -m open_construction_equipment` in place of `oce` from a source checkout. Substitute `--project yacht` and the four yacht files for the custom joinery example. Results appear under `details.quayOutfit`. Try `--without DECK-CARRIER` (shore factory finishes while `FIT` holds at `PREFIT`), `--without TRIAL` (`FIT` finishes while `TESTS` holds at `FINAL_WEIGHT`), or `--without CABIN` (shore factory holds and blocks `FIT` at `DISPATCH`).

## Equipment and evidence

| Stage | Equipment and inputs | Evidence required in real work |
|---|---|---|
| Stock and kitting | Identified `PANELS`, `FIXTURES` and `SERVICES` lots, kitting and dimensional station (`MODULE-KIT`) | Matched material certificates, non-combustible / marine fire-property approvals, lot traceability and weight tickets |
| Module factory | Cabin production line (`CABIN`) or joinery fixtures (`JOINERY`) | Controlled drawings, module revision digest, dimensional and weight verification, quarantine disposition |
| Quay transfer and lift | Quayside crane and outfitting platforms (`OUTFIT`), certified rigging | Crane load chart at radius, wind limits, lift plan, rigging inspection and confirmed crane-clear release |
| Onboard routing and seating | Low-profile module carrier (`DECK-CARRIER`), shell opening and deck shoring | Verified deck structural capacity, opening and turning clearances, temporary load path, seating survey and carrier removal |
| Services and boundaries | Marine trades, connection and fire boundary inspection tools (`FIRE-QC`) | Verified pipe/cable/HVAC hookups, rated fire-division penetration seals and independent inspection |
| Final weight and review | Commissioning instruments (`TEST`, `TRIAL`), weight register | Inclining or lightweight survey, final intact/damage stability book, flag and class review |

## Accounting, screening and custody rules

Every fixture binds `floatBasisDigest` to the live float-out hull sections, depth, water density, ballast tanks and installed `basisMass` list. Changing hull blocks or tanks without re-issuing the basis holds `FIT` at `PREFIT` (`FLOAT_BASIS_MISMATCH`). If float-out has not reached `SIMULATED_QUAY_HANDOFF`, shore-side module manufacturing still completes while `FIT` holds at `PREFIT` (`QUAY_HANDOFF_UNCONFIRMED`). Module IDs must not collide with any existing float-out `basisMass` identity.

Shore factory scheduling queues modules across `factoryCells` (`1` to `6`) in stock-arrival order, conserving whole-kilogram stock across `issued_kg + unspent_kg == input_kg`. A module whose `FACTORY` record is missing, mismatched or rejected is marked `QUARANTINED`; its consumed material is never restored to unused stock, later modules may still complete shore assembly, and onboard dispatch stops before lifting the quarantined module.

Before lifting each module, the screen checks crane capacity (`mass + rigging_kg`), transient deck gross load (`mass + carrierTare_kg`), shell loading opening `(length, width, height + carrierHeight_mm)` with `2 * margin_mm`, each corridor waypoint width/height, 90-degree turning squares against `ceil(sqrt(length^2 + width^2)) + 2 * margin_mm`, and cumulative `quay_hydrostatics` (reusing the validated float-out hull and slack-tank model) at every waypoint with carrier tare and at `FINAL_SLOT` without carrier tare. Under-keel clearance compares `quayDepth_m - maxDraft_m` against `minUnderKeel_m`.

Onboard execution evaluates `ARRIVAL → LANDED → CRANE_CLEAR → SEATED → SERVICES → BOUNDARY` in order, then `FINAL_WEIGHT`. Each module record binds case revision, module ID, role and SHA-256 `moduleDigest`. Failing `LANDED` locks crane reservation and places module mass in `cargoUnconfirmed_kg` with `vesselCondition = null`; failing `CRANE_CLEAR` holds crane reservation with module and carrier supported at the landing waypoint; failing `SEATED` releases the crane while keeping module and carrier aboard with `vesselCondition = null`. The replay leaves crane dynamics, wind, tide/squat, local deck shear/punching, fire-division testing and live inclining measurements unresolved.

The IMO intact stability code governs lightweight changes and free-surface effects during outfitting, IMO survey guidelines frame passenger/cargo fire-protection and stability verification, and OSHA shipyard standards distinguish crane, rigging and material-handling controls at outfitting berths. Consulted 2026-12-19; all repository thresholds are synthetic. [IMO 2008 Intact Stability Code, Part B §3.1](https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MSCResolutions/MSC.267%2885%29.pdf#page=39) · [IMO survey guidelines A.1207(34)](https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/AssemblyDocuments/A.1207%2834%29.pdf#page=90) · [OSHA dry docking and launching](https://www.osha.gov/ship-building-repair/dry-docking)

[Model source](../src/open_construction_equipment/quay_outfit.py) · [Regression tests](../tests/test_quay_outfit.py)

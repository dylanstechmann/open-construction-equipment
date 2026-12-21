<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-005: ANSI #80 roller-chain 10-pitch wear gauge, tensioner, sheave pin, and slack-chain switch

## Applicability and safety links
Covers vertical 2:1 lift chains & `35 mm` clevis sheave pins (`BOM-MPG-LFT-001`, `SVC-MPG-008`) and horizontal shuttle roller-chain loops (`BOM-MPG-SHT-001`, `SVC-MPG-009`; `SR-MPG-012`, `DI-MPG-CHN-001`, `AN-MPG-004A`).

## Prerequisite
Complete `PR-MPG-002` (four-source LOTO + verified zero energy + rated mechanical service props installed) before tool-removing any fixed chain mesh guard (`TRQ-MPG-010`).

## Inspection and measurement steps
1. **10-pitch wear-gauge measurement (`DI-MPG-CHN-001`, `AN-MPG-004A`):** Measure at least three loaded working zones on every ANSI #80 (`25.40 mm` pitch) chain strand under light hand tension using a calibrated vernier/10-pitch GO/NO-GO bar (`L_0 = 254.00 mm`):
   - **In-service:** `< 257.81 mm` (`< 1.5%` elongation).
   - **Plan replacement warning:** `>= 257.81 mm` to `< 259.08 mm` (`1.5%` to `< 2.0%`); log `chain_elongation_above_1p5_pct` event and schedule paired replacement.
   - **Mandatory hard retirement (NO-GO):** `>= 259.08 mm` (`>= 2.0%` elongation). Tag out immediately; replace chains in matched pairs per bay (`PART-MPG-001` / `PART-MPG-002`).
2. **Sprockets & `35 mm` sheave pins:** Inspect `Z >= 19` (`Z = 20` nominal) sprocket teeth for hooking/undercutting and inspect `35 mm` alloy sheave pins, bushings (`LUB-MPG-003`), and positive retainers (`TRQ-MPG-005`) for wear or axial play.
3. **Horizontal tensioner preload & catenary sag (`BOM-MPG-SHT-001`):** Verify screw-tensioner jam nuts (`TRQ-MPG-007`) and confirm free-span catenary sag over the `2.60 m` span stays `<= 39.0 mm` (`1.5%` ceiling; `17.95 mm` nominal at `1200 N` concept preload).
4. **Slack-chain fault switch (`SR-MPG-012`):** Verify spring-loaded idler arm trips cleanly at `<= 150 N` tension / `>= 12.0 mm` travel, latches `SLACK_CHAIN_FAULT` in the hardwired safety relay within `<= 25.0 ms`, and blocks automatic restart.
5. **Lubrication & guard restoration:** Apply metered penetrating chain oil (`LUB-MPG-002`) without contaminating dry UHMWPE shuttle tracks; reinstall and verify 100% of fixed mesh guards (`TRQ-MPG-010`).

## Stop conditions and evidence
Any chain at `>= 259.08 mm` (10-pitch), cracked link plate, hooked sprocket, damaged guard, or non-latching slack switch stops operation pending repair and `PR-MPG-008`. Record actual `mm` readings in `chainTenPitchMeasurements_mm`.

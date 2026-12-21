<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-006: Horizontal shuttle UHMWPE slide rails, bay hard stops, and travel limit switches

## Applicability and safety links
Covers dry sacrificial UHMWPE slide rails (`BOM-MPG-SHT-003`), shuttle gearmotors (`BOM-MPG-SHT-002`), bay end hard stops (`BOM-MPG-PAL-001`), and travel/proximity switches (`BOM-MPG-SEN-001`) (`SVC-MPG-010`, `SVC-MPG-011`; `SR-MPG-003`, `SR-MPG-006`, `IF-MPG-MEC-003`).

## Prerequisite
Complete `PR-MPG-002` (four-source LOTO + verified zero energy, including VFD DC-bus bleed).

## Inspection steps
1. **Dry UHMWPE wear rails (`LUB-MPG-006`, `PART-MPG-003`):** Vacuum/wipe grit from steel guide channels; **never apply oil or grease** to UHMWPE slide strips. Measure remaining sacrificial polymer thickness (`4.0 mm` concept wear allowance) and verify countersunk retainer heads (`TRQ-MPG-009`) remain recessed below the wear plane.
2. **Mechanical bay end hard stops (`SR-MPG-006`, `TRQ-MPG-008`):** Inspect bolted end-stop bumpers, mounting bolts, and base welds for impact marks, yielding, or looseness. Any shuttle overtravel impact requires structural review before reuse.
3. **Dual end-of-travel & bay-occupancy switches (`SVC-MPG-011`):** Inspect all 24 limit/inductive proximity switches for mechanical alignment, cable abrasion, and moisture ingress; verify hardwired lift-vs-shuttle mutual exclusion dry-cycle behavior under released commissioning procedure (corrupted/stuck switch latches `MUTUAL_EXCLUSION_BLOCK` or `LIMIT_SWITCH_FAULT`).
4. **Shuttle gearmotor & holding brake (`BOM-MPG-SHT-002`):** Inspect motor mounts, gearbox oil level (`LUB-MPG-005`), cooling fins, and holding brake lining/engagement.

## Stop conditions and evidence
Exposed fastener heads on UHMWPE strips, damaged hard stops, failed end-of-travel cut-out, or mutual-exclusion discrepancy stops operation until corrected and signed off under `PR-MPG-008`.

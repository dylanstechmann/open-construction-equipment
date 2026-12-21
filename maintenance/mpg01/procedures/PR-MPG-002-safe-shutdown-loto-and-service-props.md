<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
**OCE-MPG-01 CONTROLLED SERVICE TEMPLATE | Revision 0.0-concept | UNRELEASED - DO NOT EXECUTE | Approvals: none | Exact unit/configuration: TBD.**

# PR-MPG-002: Safe shutdown, four-source LOTO, zero-energy verification, and rated service props

## Applicability and safety links
Mandatory prerequisite before any hands-on inspection, lubrication, mechanical/hydraulic service, or under-pallet access (`SVC-MPG-013`; `SR-MPG-011`, `SR-MPG-013`).

## Four energy sources requiring lockable isolation and physical proof
1. **Gravitational suspended load (`SR-MPG-013`):** Remove vehicles from target and adjacent bays wherever safe; rest upper pallets onto positive mechanical drop latches AND install **rated, proof-tagged mechanical service props** before anyone enters under a pallet. Never rely on hydraulic cylinders, counterbalance valves, or chains to hold a suspended pallet during hands-on work.
2. **Electrical mains & VFD capacitors (`IF-MPG-ELC-001`, `IF-MPG-ELC-002`):** Open and lock/tag the main electrical disconnect; wait the OEM-specified VFD DC-bus discharge interval; prove `0 V` AC/DC phase-to-phase and phase-to-ground using a calibrated live-dead-live meter.
3. **Hydraulic trapped pressure (`IF-MPG-HYD-001`):** Isolate HPU pump, bleed accumulator/line pressure strictly per released hydraulic schematic after pallets are mechanically supported on service props, and prove `0 MPa` on calibrated manifold gauges before loosening any fitting.
4. **Stored spring & roller-chain tension (`DI-MPG-CHN-001`, `LC-MPG-007`):** Account for compressed drop-latch helical return springs (`140 N` preload, `2800 N/m`) and tensioned shuttle roller chains (`1200 N` preload) before unbolting pins, clevises, or tensioners.

## Stop conditions and evidence
A PLC screen, HMI indicator, or software state is **never** accepted as zero-energy proof (`SR-MPG-011`). Record every lock/tag ID, meter calibration ID, verified zero-energy reading, and service-prop proof tag ID in the controlled unit service record (`service-record-template.json`).

<!-- SPDX-License-Identifier: CERN-OHL-S-2.0 -->
# RIG4-TEST-PROTOCOL - ACMS-V2 Rig 4 M-SERVE & 2.70x1.50 m Spine Mock-Bay Verification Protocol

**Status:** `AGENT_AUTHORED_UNREVIEWED` - concept test protocol only; requires electrical/functional safety review prior to energized testing.

## 1. Pre-Run Safety Checks
1. Confirm hardwired tactile bumper STO chain, bay LOTO disconnect, and wheel-vs-outrigger mutual-exclusion relay (`0` wheel motion when outriggers deployed; `0` heavy extension when preload `< 300 N`/pad).
2. Confirm `18.0 MPa` mechanical micro-jetter relief valve cracking certificate and splash shielding on acrylic `DN 40/50/75` loop.
3. Confirm `4x M12 Gr 8.8` bay rail fastener torque and `60-min` fire shutter jam-current trip threshold.

## 2. Phase 1 - Taguchi L9(3^4) Cartridge Swap Envelope Matrix (18 Runs)
Execute `R4-L9-01..09` (`2` replicates each = `18` runs) sweeping `cartridge_mass_kg (50, 120, 250)`, `bay_height_m (0.40, 1.00, 1.55)`, `floor_slope_deg (-1.0, 0.0, +1.0)`, and `approach_offset_mm (-8.0, 0.0, +8.0)` verifying zero wall contact, outrigger preload, `SF_tip >= 1.50`, floor bearing `<= 0.50 MPa`, prove-dead `<= 1.0 V`, swap `<= 180 s`, and `< 5.0 mL` spill.

## 3. Phase 2 - 15 Spine Maintenance Mission Runs
- **5x Seeded-Fault Cartridge Swap + Commissioning (`R4-SWAP-01..05`):** Full thermal, SSCB busway, DHW, and `180/250 kg` heavy bay swaps including post-swap `<= 50 us` SSCB fault-injection trip, `IR >= 100 MOhm @ 500 V DC`, `PE <= 0.10 ohm`, and `900 kPa` proof decay (`<= 1.0 kPa`), with fire shutter confirmed closed before SSCB re-close.
- **5x Branch-Drain Micro-Jetter Runs (`R4-DRAIN-01..05`):** Clear seeded grease/scale plugs through `12 m` `DN 40/50/75` swept-elbow acrylic loop (`<= 18.0 MPa`, restored flow `95-100%`, hose coupled before pump start and depressurized before uncoupling).
- **5x T10 Stranded-Robot Tow Recoveries (`R4-TOW-01..05`):** Extract disabled `M-SERVE #1` (`0-250 kg` payload -> up to `470 kg` total, up to `1.0 deg` slope, outriggers stowed) over `18 m` + `1.20 m` `90-deg` turn in `<= 600 s`.

## 4. Data Ingestion & Gate Audit
Record all runs into the 22-column CSV template (`protocol/run-record-template.csv`) and audit offline via:
```bash
oce acms-v2 --rig4 --rig4-data path/to/rig4-runs.csv --json
```
All six assumed targets (`G-R4-01..06`) remain `ASSUMED_TARGET_UNREVIEWED` until reviewed and physically validated.

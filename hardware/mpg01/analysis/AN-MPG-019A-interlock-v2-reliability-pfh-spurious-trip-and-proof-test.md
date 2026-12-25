<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-019A: OCE-MPG-01 Interlock v2 CTMC Reliability, Spurious-Trip Availability, Proof-Test Intervals & B10d Wear-Out Screen

**Status:** `SIMULATED_UNREVIEWED` / `NOT_ASSESSED` / `UNREVIEWED` / `NOT_CERTIFIED_PL_SIL_TBD` / `INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM` / `reliabilityDataStatus: "TBD"`.
**Authorship & scope notice:** AI-assisted personal hobby and engineering research analysis (`oce mpg-interlock-reliability`), with zero physical validation, zero fabrication or operational release authority, zero manufacturer datasheet citations, and zero PL/SIL certification claims. Owner review pending.

## 1. Purpose and Live Upstream Synchronization

Wave 29 (`AN-MPG-018A`) introduced the additive `MpgInterlockSupervisorV2` / `InterlockGateV2` dual-channel (1oo2) safety logic, and Wave 30 synced its sensor-kit CAD and Offline Explorer `v1.10.0`. `AN-MPG-019A` quantifies four reliability and availability questions using pure Python 3.11+ standard-library code synced live (fail-closed on drift) against:

- **`AN-MPG-005A`** (`mpg_electrical.py`): `14,600.0` annual demand cycles (`20 cycles/day x 2 x 365`), uncapped single-channel relay+contactor $\text{MTTF}_d = 456.62\text{ yr}$ (`B10d = 2.0e6` relay, `1.0e6` contactor), $\text{DC}_{\text{avg}} = 90.0\%$, CCF score `70`, and `20.0 ms` debounce window.
- **`AN-MPG-018A`** (`mpg_interlock_v2.py`): the six dual-channel fault flags (`_FAULT_CHANNEL_NAMES`), `20.0 ms` discordance window, and `25` interlock reason codes.
- **`AN-MPG-014A`** (`mpg_dispatch_queue.py`): `10.0 veh/hr` sustainable `2L x 3B` retrieval rate at `p95 <= 180 s`.
- **`maintenance/mpg01/service-intervals.json`** (packaged for wheels): `SVC-MPG-001` (`1` day), `SVC-MPG-011` (`90` days), and `SVC-MPG-014` (`365` days).

## 2. Mathematical Formulation

### 2.1 Continuous-Time Markov Chain (CTMC) and Scaling-and-Squaring `expm`

For each safety function (`SF-01..SF-08`), a single hardware channel comprises the input sensor, positively-guided safety relay, and redundant power contactor in series:

$$\lambda_{D,\text{ch}} = \lambda_{D,\text{in}} + \lambda_{D,\text{relay}} + \lambda_{D,\text{cont}}, \qquad \lambda_D = \frac{1}{\text{MTTF}_d \cdot 8760}, \qquad \text{MTTF}_d = \frac{B_{10d}}{0.1 \, n_{\text{op,device}}}$$

Component diagnostic coverage partitions the channel rate into detected ($\lambda_{DD}$) and undetected ($\lambda_{DU}$) failure rates. The 5-state 1oo2 CTMC tracks states `(0: both OK, 1: one DD, 2: one DU, 3: one DD + one DU, 4: absorbing dangerous failure)` with repair rate $\mu = 1 / \text{MTTR}_{DD}$ ($\text{MTTR}_{DD} = 8\text{ h}$), independent per-channel rates $(1-\beta)\lambda$, and CCF transition $0 \to 4$ at rate $\beta \lambda_{DU}$ ($\beta = 0.02$ for CCF score $\ge 65$, else $0.10$).

Transient probabilities $\mathbf{p}(t) = \mathbf{p}(0)\exp(\mathbf{Q}t)$ are evaluated in pure Python via scaling-and-squaring ($\|\mathbf{Q}\Delta t / 2^s\|_\infty \le 0.5$) with an 18th-order Taylor polynomial and semigroup stepping across a 64-point trapezoidal grid on $[0, T_1]$:

$$\text{PFD}_{\text{avg}} = \frac{1}{T_1} \int_0^{T_1} p_4(t)\,dt, \qquad \text{PFH}_{\text{avg}} = \frac{p_4(T_1)}{T_1}$$

Exact closed-form parity gates verify pure-DU 1oo1 ($1 - e^{-\lambda T}$, max abs error `3.33e-16 <= 1e-12`) and independent pure-DU 1oo2 ($(1 - e^{-\lambda T})^2$, max abs error `5.55e-17 <= 1e-12`). An informational simplified IEC-style formula $\text{PFH}_{\text{IEC}} \approx 2((1-\beta)\lambda_{DU})^2 t_{CE} + \beta\lambda_{DU}$ is reported alongside the CTMC solution (ratios `0.993–1.000`).

### 2.2 Indicative Screening PFH Bands (`INDICATIVE_PFH_BAND_NOT_A_PL_CLAIM`)

| PFH Range (`/h`) | Indicative Screening Label |
|---|---|
| `< 1.0e-8` | `below_e_band` |
| `[1.0e-8, 1.0e-7)` | `e_band` |
| `[1.0e-7, 1.0e-6)` | `d_band` |
| `[1.0e-6, 3.0e-6)` | `c_band` |
| `>= 3.0e-6` | `above_c_band` |

### 2.3 Spurious Trips, Debounce Rejection & B10d Wear-Out

- Per-SF spurious trip rates: `1oo1` = $\lambda_S$, `1oo2` OR-voting = $2\lambda_S$, and informational `2oo3` $\approx 6 \lambda_S^2 \cdot \text{MTTR}_{\text{spur,yr}}$.
- Exponential glitch pass fraction through the `20.0 ms` debounce with $\tau_g = 5\text{ ms}$: $e^{-20/5} = 1.83\%$ (`98.17%` rejected).
- Annual downtime uses `0.25 h` per manual walk-inspect-reset event; active-cycle availability uses `AN-MPG-001A` `APP-MPG-COMPACT-2L3B` cycle duration (`53.01 s x 14,600 / 3600 = 214.99 h/yr`) alongside `8,760 h/yr` calendar availability.
- Mechanical wear-out evaluates $T_{10d} = B_{10d} / n_{\text{op,device}}$ across `8`, `20`, and `60` cycles/day (`x 2 x 365`) with recommended replacement $\min(T_{10d}, 20\text{ yr})$.

## 3. Synthetic Assumptions Table (`reliabilityDataStatus: "TBD"`)

| Device ID | Assumed $B_{10d}$ / $\text{MTTF}_d$ | Assumed DC | Assumed $\lambda_S$ (`/yr`) | Notes |
|---|---|---|---|---|
| `DEV-SAFETY-RELAY` | `2.0e6` cycles (from `AN-MPG-005A`) | `90%` (`DCavg`) | — | Shared output stage |
| `DEV-CONTACTOR-KM` | `1.0e6` cycles (from `AN-MPG-005A`) | `90%` (`DCavg`) | — | Redundant KM1/KM2 |
| `DEV-LIMIT-NC` | `1.0e7` cycles | `90%` | `0.05` | Positive-opening NC limit switch |
| `DEV-ESTOP-PB` | `1.0e5` cycles (`52/yr` weekly test) | `99%` | `0.01` | Dual-channel E-stop pushbutton |
| `DEV-SLACK-SW` | `1.0e6` cycles | `60%` | `0.10` | Spring-idler slack-chain switch |
| `DEV-DRAWWIRE-SKEW` | $\text{MTTF}_d = 150\text{ yr}$ | `99%` | `0.20` | Continuous electronics (v2 skew) |
| `DEV-BUMPER-SW` | `1.0e6` cycles (`12/yr` low demand) | `60%` | `0.05` | Rear elastomer bumper switch (v2) |
| `DEV-ESPE-TYPE4` | Synthetic PFH `3.0e-9 /h` | `99%` | `0.05` | Type 4 OSSD light-curtain subsystem |
| `DEV-FAN-TACH` | Availability only | — | `0.10` | Cooler-fan derate pickup (non-safety) |

## 4. Key Screening Findings

1. **1oo1 vs. 1oo2 PFH Screening:** Under the synthetic assumptions and $\beta = 0.02$, all eight safety functions sit in `e_band` (`2.51e-8` to `9.17e-8 /h`, worst `SF-04` slack chain) under 1oo1 and move into `below_e_band` (`5.01e-10` to `3.50e-9 /h`, `8x–50x` reduction, worst `SF-05` governed by the Type 4 curtain's `3.0e-9 /h` subsystem floor) under 1oo2.
2. **Honest Dual-Channel BOM Finding (`bomModified: false`):** While `SEN-GRP-05` (OSSD light curtain) and `SEN-GRP-06` (dual-channel E-stop) already represent dual-channel hardware, `SEN-GRP-01..04` (`24` switches in `BOM-MPG-SEN-001`) count single-contact NC switches. Realizing true 1oo2 hardware independence requires upgrading those `4` groups to dual-contact (2 NC) positive-opening switches at the same device count (`TBD`; BOM untouched in Wave 31).
3. **Spurious-Trip Trade-Off:** Moving from 1oo1 to 1oo2 OR-voting doubles safety spurious trips from `0.56 /yr` to `1.12 /yr` (exact `2.0x`), adding `0.14 h/yr` of manual reset downtime (`0.28 h/yr` total, `99.870%` active-cycle availability, `99.997%` calendar availability, `2.8 veh/yr` lost capacity at `10 veh/hr`).
4. **Proof-Test Gaps & B10d Wear-Out:** Existing `SVC-MPG-001` (`1 d`) and `SVC-MPG-011` (`90 d`) intervals are well within the bisected `d_band` ceilings for `SF-01..06`, whereas the two new Wave 29/30 v2 sensors (`SF-07` draw-wire skew transducers and `SF-08` rear-bumper impact switches) have **no assigned `SVC-*` schedule entry (`2` `PROOF_TEST_GAP` findings)**. Under `60 cycles/day` valet duty (`43,800 ops/yr`), `DEV-CONTACTOR-KM` and `DEV-SLACK-SW` drop to `T10d = 22.83 yr` (`0` devices under `20 yr`, though close enough to warrant tracking once real datasheets are selected).

## 5. Exclusions and Limitations

- No ISO 13849-1 PL or IEC 61508/62061 SIL certification claim is made.
- No vendor datasheets, FMEDAs, or OREDA/SN 29500 databases are cited; all new parameters are `TBD`.
- Proof tests assume perfect renewal (`PTC = 100%`), constant exponential failure rates, and single-device-per-channel active-bay series paths.
- Hardware BOMs, hazard registers, safety requirements, and maintenance schedules are intentionally unmodified.

## 6. Reproducibility

```bash
oce mpg-interlock-reliability --output-dir builds/analysis/mpg-interlock-reliability --json
```
Produces byte-identical `result.json` and pure-ASCII CSP-safe `DWG-MPG-19-interlock-reliability-pfh-spurious-trip-and-proof-test.svg`.

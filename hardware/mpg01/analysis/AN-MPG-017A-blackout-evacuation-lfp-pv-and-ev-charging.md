<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-017A — Grid Blackout Emergency Evacuation, Shared `OCE-CTL-01` LFP BESS Peak-Shaving, `46.8 m^2` Rooftop PV Canopy & Moving-Pallet EV Charging

**CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`, `physicalValidationPerformed: false`, `fabricationRelease: false`, `powerBlackoutEvDesignStatus: "TBD"`).** This AI-assisted hobby and engineering research note documents deterministic electrical resilience, energy storage, rooftop solar canopy, and moving-pallet EV charging screens for **OCE-MPG-01** synchronized live with `AN-MPG-001A`, `AN-MPG-005A`, `AN-MPG-013A`, and `OCE-CTL-01`'s shared `96 V / 30 kWh` LFP pack (`PART-BAT-LFP-PACK`, `AN-ELC-001A`). Nothing here constitutes a utility interconnection study, UL 9540 / UL 9540A BESS listing, UL 2594 / IEC 61851 EVSE certification, NEC Article 625/705/706 design, financial payback claim, or fabrication release.

## Reproducibility

```bash
oce mpg-power-blackout-ev --output-dir builds/analysis/mpg-power-blackout-ev --json
```

Outputs pure-ASCII `result.json` (validated against strict Draft 2020-12 `schemas/mpg-power-blackout-ev-result.schema.json`) and CSP-safe 3-panel SVG `DWG-MPG-17-blackout-evacuation-lfp-pv-and-ev-charging.svg`.

## 1. Exact BFS Full-Garage Blackout Evacuation (`DI-MPG-CAP-001`, `HZ-MPG-001`, `SR-MPG-004`)

Running an exact minimum-move BFS evacuator across every parked stall (`5` vehicles in `2L x 3B` hydraulic; `7` vehicles in `4L x 2B` all-chain tower with `L0 + L3` slides; `35.0 s` driver apron exit per rescued car; `94%` inverter efficiency; energy conservation parity error `< 1e-9 Wh`):

| Configuration | Exact BFS Moves | Total Time (with Driver Exits) | Mech / Aux AC Energy (Wh) | Total DC Energy (kWh) | Manual Gravity Bypass Only | Dedicated `2.0 kWh` UPS (`5 kW` Inv) | Shared `OCE-CTL-01` `30 kWh` LFP (`PART-BAT-LFP-PACK`) |
|---|---|---|---|---|---|---|---|
| `2L x 3B` Hydraulic (`5` cars) | **`7`** (`2` empty up, `3` loaded down, `2` empty shuttles) | `6.09 min` | `8.23` / `35.52 Wh` | **`0.0465 kWh`** | **`3/5` (`2` trapped!)** | `5/5` (`38` evacuations, `27.5 h` sleep hold) | `5/5` (**`580` evacuations**) |
| `4L x 2B` All-Chain (`7` cars) | **`36`** (`1` loaded + `12` empty up, `13` loaded + `1` empty down, `9` shuttles) | `20.62 min` | `73.18` / `120.29 Wh` | **`0.2058 kWh`** | **`1/7` (`6` trapped!)** | `7/7` (`8` evacuations, `25.0 h` sleep hold) | `7/7` (**`131` evacuations**) |

**Key finding:** Pure manual hydraulic gravity-bypass valves cannot clear an entire `2L x 3B` garage (`3/5` rescued; `2` upper vehicles remain trapped because empty ground pallets must be lifted and shuttled back out of the way), and fail-safe spring-applied brakes on `4L x 2B` chain towers strand `6/7` cars without power. Because full-garage evacuation energy is only `0.0465–0.2058 kWh` DC, even a compact `2.0 kWh` UPS guarantees `100%` evacuation, while sharing `PART-BAT-LFP-PACK` enables hundreds of evacuations and multi-day off-grid operation.

## 2. Residential `230 V` 1-Phase vs. Commercial `400 V` 3-Phase & Shared `96 V` LFP BESS Peak-Shaving (`IF-MPG-ELC-001`, `AN-ELC-001A`)

Synced to `AN-MPG-005A` (`30 m`, `10 mm^2` Cu feeder at `75 C`) and `AN-ELC-001A` (`V_oc = 96.0 V`, `30.0 kWh`, `27.0 kWh` usable @ `90%` DoD, `R_int = 0.03 Ohm`):

$$I_{\text{pack}} = \frac{V_{oc} - \sqrt{V_{oc}^2 - 4 R_{\text{int}} P_{dc}}}{2 R_{\text{int}}}, \qquad \left|(V_{oc} - I_{\text{pack}} R_{\text{int}}) I_{\text{pack}} - P_{dc}\right| \le 1.23 \times 10^{-11}\text{ W}$$

| Feeder Scenario | Supply | Peak Grid Current (A) | Feeder Voltage Drop (%) | Passes `<= 5%` Screen? | Fits Residential `16 A`? |
|---|---|---|---|---|---|
| `COMMERCIAL_400V_3PH_VFD` (`AN-MPG-005A`) | `400 V` 3-ph | `34.73 A` | `1.127%` | **PASS** | No |
| `RESIDENTIAL_230V_1PH_DOL` (`6.0x`) | `230 V` 1-ph | `348.77 A` | **`19.561%`** | **FAIL** | No |
| `RESIDENTIAL_230V_1PH_VFD_SOFT` (`1.8x`) | `230 V` 1-ph | `104.63 A` | **`5.868%`** | **FAIL** | No |
| `RESIDENTIAL_230V_1PH_16A_WITH_LFP_BESS` (`3 kW` trickle) | `230 V` 1-ph | **`13.31 A`** | **`0.746%`** | **PASS** | **YES** |

On the DC bus, `PART-BAT-LFP-PACK` supplies the `3.75 kW` active single-bay lift at `42.10 A` (`94.74 V`, `0.135 C`, `53.2 W` $I^2R$) and even the full `14.21 kW` sequential interlock peak (`15.12 kW` DC) at **`166.13 A` (`91.02 V`, `0.532 C`, `828.0 W` $I^2R$)** — safely inside `OCE-CTL-01`'s `18.0 kW` continuous screen (`AN-ELC-001A`).

## 3. `46.8 m^2` C-Box Rooftop Solar PV Canopy (`7.20 kWp`) & `350 W` Standby Dominance (`AN-MPG-013A`, `LC-MPG-001`)

Mounting `18 x 400 Wp` (`1.90 m^2`, `21.05%` eff) modules on the `7.8 x 6.0 m` (`46.8 m^2`) C-box roof canopy yields **`7.20 kWp` DC** (`652 kg` panels + racking -> `+1.598 kN` or `+7.84%` on an interior `2L` column's `20.38 kN` design axial load, keeping AISC buckling margin `> 71x`).

- **Standby dominance finding (`40` cycles/day):** Mechanical lifting/shuttling (`1.173 kWh/d`) + active cooler fan (`0.250 kWh/d`) total only `1.423 kWh/d`, whereas always-on `350 W` cabinet aux consumes **`8.400 kWh/d` (`85.51%` of `9.823 kWh/d`)**. Enabling `60 W` PLC/VFD idle sleep (`20 h` sleep + `4 h` active, keeping hardwired `24 V` safety relays live) cuts daily demand **`59.04%` (`9.823 -> 4.023 kWh/d`, saving `2,117 kWh/yr`)**.
- **Solar yield (`0.80` PR):** `17.28 kWh/d` (`3.0 PSH` winter, **`4.29x`** sleep demand -> `+13.26 kWh/d` / `73.6 km/d` EV surplus), `25.92 kWh/d` (`4.5 PSH` temperate, **`6.44x`** -> `+21.90 kWh/d` / `121.6 km/d`), and `34.56 kWh/d` (`6.0 PSH` sunny, **`8.59x`** -> `+30.54 kWh/d` / `169.6 km/d`).

## 4. Moving-Pallet EV Charging Topologies & Dynamic IEC 61851 Load Management (`IF-MPG-ELC-002`, `SR-MPG-002`)

- **Connector trade-off:** Manual stationary wall plugs inhibit puzzle shuffling while plugged in; drag-chain umbilicals work on `2L` only with flex-fatigue inspection; **spring-loaded stationary busbar docking pads interlocked to `SR-MPG-002` mechanical drop-latch switches** eliminate moving HV cables and live travel voltage across both `2L` and `4L` towers.
- **Dynamic load sharing (`5` stalls x `7.2 kW` cap, `8 h` overnight dwell, `0.18 kWh/km`):**
  - Unmanaged `5 x 7.2 kW + 14.21 kW` garage peak = **`50.21 kW` (`72.48 A`)**, overloading both `400 V / 32 A` (`226.5%`) and `400 V / 63 A` (`115.0%`).
  - **Dynamic IEC 61851 pilot-current curtailment** keeps peak feeder load strictly `<= 100%` while delivering **`4.25 kW/stall` (`34.03 kWh` / `189 km` overnight)** on `32 A` and **`7.15 kW/stall` (`57.18 kWh` / `318 km` overnight)** on `63 A`.

**Exclusions:** Excludes utility interconnection studies, IEEE 1547 anti-islanding certification, UL 9540 / UL 9540A BESS testing, NFPA 855 fire setbacks, UL 2594 / IEC 61851 EVSE certification, NEC Article 625/705/706 permitting, TMY3 hourly shade/irradiance modeling, electricity tariffs/ROI, and any physical validation or build release.

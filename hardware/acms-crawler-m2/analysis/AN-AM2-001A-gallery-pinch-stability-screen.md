<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-AM2-001A - ACMS-CRAWLER-M2 gallery pinch clearance, ENG-C07 corner clash, ENG-C03 tip-over, 48 V / 10 A dock duty, and SF0 stopping screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## Scope and trace IDs

All calculations are strictly SI (`kg`, `m`, `N`, `N*m`, `m/s`, `m/s^2`, `V`, `A`, `W`, `Wh`, `s`, `h`) with $g = 9.80665\ \text{m/s}^2$. Upstream R0 corpus contradictions **`ENG-C03`** and **`ENG-C07`** (and related **`ENG-C06`**) are evaluated quantitatively without modifying the R0 corpus.

- **Design inputs:** `DI-AM2-ENV-L001`, `DI-AM2-ENV-W001`, `DI-AM2-ENV-H001`, `DI-AM2-MASS-001`, `DI-AM2-PAY-001`, `DI-AM2-SPD-001`, `DI-AM2-BAT-V001`, `DI-AM2-STR-001`, `DI-AM2-BRK-001`, `DI-AM2-TURN-001`.
- **Load cases:** `LC-AM2-001`..`LC-AM2-006` (all remain `TBD`).
- **Interfaces & safety:** `IF-AM2-MEC-001`, `IF-AM2-MEC-002`, `IF-AM2-ELC-001`, `IF-AM2-DAT-002`, `IF-AM2-SAF-001`, `SR-AM2-001`..`SR-AM2-009`, `ACMS-IF-011`, `ACMS-IF-012`, `ACMS-IF-015`, `ACMS-IF-016`, `ACMS-IF-036`, `ACMS-IF-037`.

## Deterministic SI equations and screening results

### 1. Plan diagonal and 1.35 m straight pinch clearance (`LC-AM2-001`, `ACMS-IF-015`)

For the normative `M2` plan footprint $L = 1.10\ \text{m}$ and $W = 0.70\ \text{m}$:

$$D_{\text{M2}} = \sqrt{L^2 + W^2} = \sqrt{1.10^2 + 0.70^2} = \sqrt{1.70} = 1.30384\ \text{m}\ (1,303.84\ \text{mm})$$

- **1.35 m pinch diagonal clearance:** $\Delta_{\text{pinch,diag}} = W_{\text{pinch}} - D_{\text{M2}} = 1.350 - 1.30384 = +0.04616\ \text{m}$ (**`+46.16 mm`**, i.e., `+46.2 mm`, which is `3.84 mm` tighter than the rounded `50 mm` narrative in `architecture-v1.md` s6).
- **Straight-line lateral clearance per side in 1.35 m pinch:** $(1.35 - 0.70)/2 = 0.325\ \text{m}$ (`325.0 mm` per side).
- **Straight-line lateral clearance per side in 0.90 m terminal alcove (`ACC-001`):** $(0.90 - 0.70)/2 = 0.100\ \text{m}$ (`100.0 mm` per side; straight-in/straight-out only).
- **Straight axial cassette pull-out cross-check (`ENG-C06`):** $0.60\ \text{m}\ \text{cartridge} + 1.10\ \text{m}\ \text{crawler} = 1.70\ \text{m}$, failing the `1.35 m` pinch by **`-350.0 mm`** and a `1.45 m` net aisle (`1.80 - 0.35 m` bay projection) by **`-250.0 mm`**.

### 2. Orthogonal 0.90 m corridor inner-corner clash (`ENG-C07`, `LC-AM2-001`)

`architecture-v1.md` s9 (`ACC-006`) retains `DD06`'s `900 mm` marked route with a `1.20 m` turn spec, contradicting s6's `>= 1.80 m` turn-node rule:

- **Turn-circle check:** $1.200 - 1.30384 = -0.10384\ \text{m}$ (**`-103.84 mm`** smaller than `M2`'s exact diagonal; **`-600.0 mm`** below the `1.80 m` turn node).
- **Centerline turn-radius check ($R_c = 1.20\ \text{m}$ in an orthogonal $W_{\text{route}} = 0.90\ \text{m}$ corridor):**

$$R_{\text{in}} = R_c - \frac{W}{2} = 1.20 - 0.35 = 0.8500\ \text{m}$$

$$R_{\text{out}} = \sqrt{\left(R_c + \frac{W}{2}\right)^2 + \left(\frac{L}{2}\right)^2} = \sqrt{1.55^2 + 0.55^2} = 1.6447\ \text{m}\quad (\text{swept width } R_{\text{out}} - R_{\text{in}} = 0.7947\ \text{m})$$

$$R_{\text{corner}} = \left(R_c - \frac{W_{\text{route}}}{2}\right)\sqrt{2} = 0.75\sqrt{2} = 1.06066\ \text{m}$$

$$\Delta_{\text{corner}} = R_{\text{in}} - R_{\text{corner}} = 0.8500 - 1.06066 = -0.21066\ \text{m}\quad (\mathbf{-210.7\ \text{mm\ inner-corner\ clash}})$$

**Screening conclusion (`ENG-C07`):** Turning in a `0.90 m` orthogonal corridor at $R_c = 1.20\ \text{m}$ physically wedges the crawler inner corner by **`-210.7 mm`**. Operations must restrict all yaw maneuvers to `>= 1.80 m` turn nodes (`SR-AM2-006`) and treat `0.90 m` alcoves strictly as dead-end straight-in/straight-out bays.

### 3. Tip-over stability margin for `ENG-C03` (`80 kg` vs `150 kg` body; `8 kg` vs `20 kg` arm, `LC-AM2-002`)

Using a representative conceptual CG layout (track contact half-length $x_{\text{tip}} = +0.50\ \text{m}$, rear-biased 48 V LFP body CG $x_{\text{cg}} = -0.05\ \text{m}$ giving restoring lever $l_{\text{body}} = 0.55\ \text{m}$, $z_{\text{cg}} = 0.45\ \text{m}$; extended payload CG at $x_{\text{pay}} = +0.70\ \text{m}$ giving forward cantilever $l_{\text{pay}} = 0.20\ \text{m}$ ahead of the front track edge at $z_{\text{pay}} = 1.15\ \text{m}$; lateral outer track edge $y_{\text{tip}} = 0.35\ \text{m}$ with lateral side-transfer cantilever $l_{\text{lat}} = 0.30\ \text{m}$):

$$M_{\text{stab,fwd}} = m_{\text{body}} g l_{\text{body}},\qquad M_{\text{ov,stat}} = m_{\text{pay}} g l_{\text{pay}},\qquad SF_{\text{stat}} = \frac{M_{\text{stab,fwd}}}{M_{\text{ov,stat}}}$$

$$M_{\text{ov,dyn}}(a_b) = M_{\text{ov,stat}} + m_{\text{body}} a_b z_{\text{cg}} + m_{\text{pay}} a_b z_{\text{pay}},\qquad M_{\text{ov,ext}} = M_{\text{ov,stat}} + F_{\text{coupler}} z_{\text{pay}}\ (F_{\text{coupler}} = 120\ \text{N})$$

| Body mass (kg) | Payload (kg) | $M_{\text{stab,fwd}}$ (N*m) | $SF_{\text{stat}}$ ($0.20\ \text{m}$ fwd) | $SF_{\text{dyn}}$ ($a_b = 2.5\ \text{m/s}^2$) | $SF_{\text{ext}}$ (`+120 N` pull) | $SF_{\text{lat}}$ ($0.30\ \text{m}$ side) |
|---:|---:|---:|---:|---:|---:|---:|
| 80 (`DD02 M2`) | 8 (`DD06-FLT-002`) | 431.5 | 27.50 | 3.35 | 2.81 | 11.67 |
| 80 (`DD02 M2`) | 20 (`DD06-AS-03`) | 431.5 | 11.00 | 2.31 | 2.43 | 4.67 |
| 80 (`DD02 M2`) | 35 (`CT-01` panel) | 431.5 | 6.29 | 1.66 | 2.09 | 2.67 |
| 80 (`DD02 M2`) | 180 (`CT-02` AHU) | 431.5 | 1.22 | — | **0.88 (TIPS)** | **0.52 (TIPS)** |
| 80 (`DD02 M2`) | 250 (`ACMS-IF-011`) | 431.5 | **0.88 (TIPS)** | — | **0.69 (TIPS)** | — |
| 150 (`DD06-FLT-002`) | 8 (`DD06-FLT-002`) | 809.0 | 51.56 | 3.90 | 5.26 | 21.88 |
| 150 (`DD06-FLT-002`) | 20 (`DD06-AS-03`) | 809.0 | 20.62 | 3.05 | 4.57 | 8.75 |
| 150 (`DD06-FLT-002`) | 35 (`CT-01` panel) | 809.0 | 11.79 | 2.39 | 3.92 | 5.00 |
| 150 (`DD06-FLT-002`) | 180 (`CT-02` AHU) | 809.0 | 2.29 | — | 1.65 | **0.97 (TIPS)** |

**Screening conclusion (`ENG-C03`):** Both `80 kg` and `150 kg` chassis maintain `> 2.3x` dynamic stability for `8-20 kg` routine modules when retracted close to the front track edge, though `DD06-FLT-002`'s `8 kg` arm rating falls `-12 kg` short of `20 kg` routine modules. Neither `80 kg` nor `150 kg` can laterally extract a `180 kg` `CT-02` cartridge (`SF_lat = 0.52` and `0.97 < 1.0`), and an `80 kg` chassis tips statically under `250 kg` (`SF = 0.88`) or `180 kg` with `120 N` coupler pull (`SF = 0.88`), quantitatively confirming why `ENG-C03` mandates unified `>= 25 kg` arm sizing plus bay-integrated lift assist for cartridges `> 20 kg`.

### 4. 48 V / 10 A dock recharge vs. 6 h shift duty (`LC-AM2-005`, `DD06-ACC-004`)

Nominal dock port power (`DD06-ACC-004`):

$$P_{\text{dock,nom}} = V_{\text{dock}} I_{\text{dock}} = 48\ \text{V} \times 10\ \text{A} = 480.0\ \text{W}$$

With `75%-85%` wireless transfer efficiency (`DD06 s4.2`), net battery charge power is $P_{\text{net}} = 360.0\text{--}408.0\ \text{W}$. For an illustrative indoor `48 V / 40 Ah` (`1.92 kWh`) LFP pack cycled across `20%-90%` SoC ($\Delta E = 1.344\ \text{kWh}$):

- **Sustainable 6 h shift average draw:** $P_{\text{avg}} = 1,344\ \text{Wh} / 6\ \text{h} = 224.0\ \text{W}$ (or `256.0 W` at `80%` DoD) covering traction, mast cycles, sensors, and compute.
- **20%-90% dock recharge time on 48 V / 10 A port:** $t_{\text{chg}} = 1,344 / (360\text{--}408) = \mathbf{3.29\text{--}3.73\ \text{h}}$.
- **Contrast with DD06 32-min fast-charge analogue:** Recharging `1.344 kWh` in `32 min` (`0.533 h`) at `85%` wireless efficiency would require **`61.8 A`** at `48 V` (`6.2x` above the `10 A` `DD06-ACC-004` port rating), demonstrating that either opportunity-docking / `N+1` fleet rotation or higher-current conductive dock contacts must be engineered before G1.

### 5. `0.60 m/s` SF0 stopping distance (`LC-AM2-004`, `ACMS-IF-036`, `P-1 T4`)

For $v = 0.60\ \text{m/s}$, worst-case response $t_{\text{resp}} = 0.10\ \text{s}$ (`100 ms`), detection zone `1.35 m` minus `0.15 m` margin giving usable clearance $d_{\text{clear}} = 1.20\ \text{m}$, and gallery floor grade $s = \tan\theta \in \{0\%, 2\%\}$ (`2%` floor drainage trench fall):

$$d_{\text{stop}} = v t_{\text{resp}} + \frac{v^2}{2(a_{\text{brake}} - g \sin\theta)}$$

| Grade (%) | $g\sin\theta$ ($\text{m/s}^2$) | Brake decel $a_b$ ($\text{m/s}^2$) | Reaction $v t_r$ (m) | Braking dist (m) | Total $d_{\text{stop}}$ (m) | Margin vs `1.20 m` (m) | Min required $\mu_{\text{req}}$ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 0.000 | 1.5 | 0.060 | 0.120 | 0.180 | +1.020 | 0.016 |
| 0.0 | 0.000 | 2.5 | 0.060 | 0.072 | 0.132 | +1.068 | 0.016 |
| 2.0 | 0.196 | 1.5 | 0.060 | 0.138 | 0.198 | +1.002 | 0.036 |
| 2.0 | 0.196 | 2.5 | 0.060 | 0.078 | 0.138 | +1.062 | 0.036 |
| 2.0 | 0.196 | **0.0 (torque-off)** | 0.060 | **Runaway** | **Unbounded** | **FAIL** | — |

**Screening conclusion (`LC-AM2-004`):** With fail-safe spring-applied holding brakes (`a_b >= 1.5 m/s^2`, `SR-AM2-002`), stopping distance (`0.132-0.198 m`) clears `1.20 m` by `> 1.00 m`; however, pure torque-off without independent spring brakes fails immediately into downhill runaway on the `2%` gallery drainage slope (`g sin theta = 0.196 m/s^2`).

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine crawler-m2 --json
```

## Exclusions

Excludes 3D structural FEA of the lightweight indoor frame and vertical mast, nonlinear drop-latch impact dynamics, wheel-floor wet/dusty tribology testing, battery thermal-runaway propagation modeling, electromagnetic compatibility testing, formal ISO 13849-1 / ISO 19014-1 `PLr` certification, and physical validation.

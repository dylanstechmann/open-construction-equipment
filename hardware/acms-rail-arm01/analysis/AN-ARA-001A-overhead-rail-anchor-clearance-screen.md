<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-ARA-001A - ACMS-RAIL-ARM-01 ENG-C04 ceiling stack, ACC-014 M8 printed-wall anchor pullout, HSS rail bending, trolley drive, and catch-line arrest screen

**Status:** agent-authored, partial, synthetic, and **UNREVIEWED**.<br>
**Acceptance:** **NOT_ASSESSED**.<br>
**Physical validation performed:** **false**.<br>
**Commercial distribution in scope:** **false** (pure engineering, research, and theoretical creation).

## Scope and trace IDs

All calculations are strictly SI (`kg`, `m`, `mm`, `N`, `N*m`, `Pa`, `MPa`, `m/s`, `m/s^2`, `W`) with $g = 9.80665\ \text{m/s}^2$. Upstream R0 corpus blockers **`ENG-C04`** and **`ACC-014`** are evaluated quantitatively without modifying the R0 corpus.

- **Design inputs:** `DI-ARA-ENV-L001`, `DI-ARA-ENV-W001`, `DI-ARA-ENV-H001`, `DI-ARA-PAY-001`, `DI-ARA-RCH-001`, `DI-ARA-ANC-P001`, `DI-ARA-ANC-001`, `DI-ARA-STR-001`, `DI-ARA-CLR-001`.
- **Load cases:** `LC-ARA-001`..`LC-ARA-006` (all remain `TBD`).
- **Interfaces & safety:** `IF-ARA-MEC-001`..`004`, `IF-ARA-SAF-001`, `IF-ARA-SAF-002`, `SR-ARA-001`..`SR-ARA-009`, `ACMS-IF-011`, `ACMS-IF-015`, `ACMS-IF-016`, `ACMS-IF-022`, `ACMS-IF-036`, `ACMS-IF-037`, `ACC-014`.

## Deterministic SI equations and screening results

### 1. Overhead gallery ceiling stack clash (`ENG-C04`, `LC-ARA-001`, `ACMS-IF-015`)

Permanent gallery structural clear height is $H_{\text{gal}} = 2,100\ \text{mm}$ (`ACMS-IF-015`), while full-height cartridges `DD02-CT-02` (AHU/ERV, `180 kg`) and `DD02-CT-06` (battery buffer, `220 kg`) stand $H_{\text{cart}} = 2,100\ \text{mm}$ tall with bay openings $H_{\text{open}} = H_{\text{cart}} + 25 = 2,125\ \text{mm}$. Adding `ACMS-RAIL-ARM-01`'s overhead hardware stack ($h_{\text{beam}} = 140\ \text{mm}$ HSS rail + $h_{\text{trolley}} = 180\ \text{mm}$ trolley carriage = $h_{\text{stack}} = 320\ \text{mm}$, within `ENG-C04`'s `150-350 mm` parametric hoist range):

$$H_{\text{clear,under}} = H_{\text{gal}} - h_{\text{stack}} = 2,100 - 320 = 1,780\ \text{mm}$$

$$\Delta_{\text{cart}} = H_{\text{clear,under}} - H_{\text{cart}} = 1,780 - 2,100 = \mathbf{-320\ \text{mm\ (CLASH)}}$$

$$\Delta_{\text{open}} = H_{\text{clear,under}} - H_{\text{open}} = 1,780 - 2,125 = \mathbf{-345\ \text{mm\ (CLASH)}}$$

| Configuration | Ceiling $H_{\text{gal}}$ (mm) | Overhead stack (mm) | Clear under trolley (mm) | Margin vs `2,100 mm` CT-02/CT-06 (mm) | Margin vs `2,125 mm` bay opening (mm) | Verdict |
|---|---:|---:|---:|---:|---:|---|
| Current R0 corpus + parametric min hoist (`150 mm`) | 2,100 | 150 | 1,950 | -150 | -175 | **FAIL (`ENG-C04`)** |
| Current R0 corpus + `ACMS-RAIL-ARM-01` (`140+180 mm`) | 2,100 | 320 | 1,780 | **-320** | **-345** | **FAIL (`ENG-C04`)** |
| Current R0 corpus + parametric max hoist (`350 mm`) | 2,100 | 350 | 1,750 | -350 | -375 | **FAIL (`ENG-C04`)** |
| Resolution A: cap cartridges `<= 1,750 mm` (`1,775 mm` open) | 2,100 | 320 | 1,780 | +30 | +5 | Marginal pass |
| Resolution B: raise gallery ceiling to `2,500 mm` | 2,500 | 320 | 2,180 | **+80** | **+55** | **PASS** |

### 2. `ACC-014` M8 wall anchor pullout in 3D-printed concrete cavity walls (`LC-ARA-002`)

`ACC-014` (`DD06-ACC-007`) specifies `M8` rail anchors at $p_{\text{anc}} = 1.00\ \text{m}$ pitch with a $150\ \text{kg}$ ($1,471.0\ \text{N}$) reaction datum without a floor prop. Evaluating `ACMS-RAIL-ARM-01` at nominal payload $m_{\text{pay}} = 100\ \text{kg}$ with dynamic lift factor $k_{\text{dyn}} = 1.25$ ($F_{\text{pay,dyn}} = 100 \times 9.80665 \times 1.25 = 1,225.8\ \text{N}$) cantilevered at reach $r_{\text{arm}} = 1.10\ \text{m}$ plus synthetic trolley/arm deadweight $m_{\text{dead}} = 180\ \text{kg}$ ($W_{\text{dead}} = 1,765.2\ \text{N}$) offset $0.45\ \text{m}$ from the wall face, assuming the governing wall bracket at `1.0 m` pitch carries $65\%$ of total reaction across four M8 anchors (two top tension bolts, two bottom shear/compression bolts, vertical bolt spacing $d_{\text{bolt}} = 0.20\ \text{m}$):

$$V_{\text{bracket}} = 0.65 (F_{\text{pay,dyn}} + W_{\text{dead}}) = 0.65 (1,225.8 + 1,765.2) = 1,944.2\ \text{N}\quad (\mathbf{1.32\times}\text{ the }150\ \text{kg}\ \text{ACC-014 datum})$$

$$M_{\text{bracket}} = 0.65 (F_{\text{pay,dyn}} r_{\text{arm}} + W_{\text{dead}} \cdot 0.45) = 1,392.8\ \text{N}\cdot\text{m}$$

$$T_{\text{top,pair}} = \frac{M_{\text{bracket}}}{d_{\text{bolt}}} = 6,963.9\ \text{N},\qquad T_{\text{per M8}} = 3,482.0\ \text{N},\qquad V_{\text{per M8}} = 486.0\ \text{N}$$

- **M8 Class 8.8 steel bolt tensile capacity:** $N_{sa} = A_s F_u = 36.6\ \text{mm}^2 \times 800\ \text{MPa} = 29,280\ \text{N}$ ($SF_{\text{steel}} = 8.41$ — steel shank does **not** govern).
- **Concrete cone breakout screen ($f'_c = 25\ \text{MPa}$, shallow $h_{\text{ef}} = 60\ \text{mm}$ bounded by printed cavity wall):**
  - Uncracked cast concrete single anchor ($k_c = 10$): $N_{cb0} = 10\sqrt{25}\cdot 60^{1.5} = 23,238\ \text{N}$.
  - Cracked 3D-printed concrete with $k_c = 7$ and $0.60$ interlayer tensile derating: $N_{cb,\text{print}} = 0.60 \times 7\sqrt{25}\cdot 60^{1.5} = 9,760\ \text{N}$ (single-anchor $SF = 2.80$).
  - **Closely spaced top tension pair overlap ($\approx 0.65\times$ group cone reduction -> $6,344\ \text{N}$ pair capacity vs. $6,964\ \text{N}$ pair demand):** **$SF_{\text{group}} = 0.91 < 1.00$ (FAIL)**.

**Screening conclusion (`ACC-014`):** Standalone post-installed `M8` wall anchors in unreinforced 3D-printed concrete cavity walls fail group cone-breakout screening (`SF = 0.91`) even before catch-line drop-arrest shock loads (`10.65 kN`). Safe implementation requires floor-supported stanchions (as modeled conceptually in `cad/acms_rail_arm01_concept.scad`) or continuous cast-in structural steel wall ledger embeds verified by `ACMS-G3` physical pullout tests (`SR-ARA-001`).

### 3. Twin overhead HSS `140 x 90 x 6.3 mm` rail beam bending & `L/360` deflection (`LC-ARA-003`)

Over clear span $L_{\text{span}} = 3.20 - 0.11 = 3.09\ \text{m}$ with $E = 200\ \text{GPa}$, A500 Grade B $F_y = 317\ \text{MPa}$, hollow rectangular section properties $I_x = 7.243 \times 10^{-6}\ \text{m}^4$, $S_x = 103.47 \times 10^{-6}\ \text{m}^3$, and worst-case $70\%$ eccentric mid-span point load $P_{\text{gov}} = 0.70 (1,225.8 + 1,765.2) = 2,093.7\ \text{N}$:

$$M_{\max} = \frac{P_{\text{gov}} L_{\text{span}}}{4} = 1,617.4\ \text{N}\cdot\text{m},\qquad \sigma_b = \frac{M_{\max}}{S_x} = 15.63\ \text{MPa}\quad (SF_y = 20.28)$$

$$\delta_{\text{mid}} = \frac{P_{\text{gov}} L_{\text{span}}^3}{48 E I_x} = 0.89\ \text{mm}\quad \text{vs.}\quad \frac{L_{\text{span}}}{360} = 8.58\ \text{mm}\quad \left(\frac{\delta_{\text{mid}}}{L/360} = 0.10\right)$$

### 4. ANSI-80 trolley drive, `2.2 kW` motor, and UHMWPE `PV` screen (`LC-ARA-005`)

For moving trolley + arm + payload mass $m_{\text{move}} = 280\ \text{kg}$, dry UHMWPE friction $\mu = 0.15$, travel speed $v = 0.40\ \text{m/s}$, acceleration $a = 0.50\ \text{m/s}^2$, drive efficiency $\eta = 0.75$, and four $120 \times 50\ \text{mm}$ wear pads ($A_{\text{pads}} = 0.024\ \text{m}^2$):

$$F_{\text{chain}} = m_{\text{move}} (\mu g + a) = 280 (0.15 \times 9.80665 + 0.50) = 551.9\ \text{N}\quad (\text{ANSI-80 UTS } 64.5\ \text{kN} \Rightarrow SF = 116.9)$$

$$P_{\text{mech}} = F_{\text{chain}} v = 220.8\ \text{W},\qquad P_{\text{elec}} = \frac{P_{\text{mech}}}{0.75} = 294.3\ \text{W}\quad (\ll 2,200\ \text{W nominal drive})$$

$$p_{\text{pad}} = \frac{m_{\text{move}} g}{A_{\text{pads}}} = 0.114\ \text{MPa},\qquad PV = p_{\text{pad}} v = 0.0458\ \text{MPa}\cdot\text{m/s}\quad (< 0.10\ \text{MPa}\cdot\text{m/s dry synthetic limit})$$

### 5. Overhead passive catch-line dynamic drop-arrest screen (`LC-ARA-006`, `DD06 s4.8`)

Arresting $m_{\text{move}} = 280\ \text{kg}$ ($W_{\text{drop}} = 2,745.9\ \text{N}$) across $h_{\text{drop}} = 50\ \text{mm}$ slack onto a synthetic catch-line/anchor stiffness $k_{\text{catch}} = 2.0 \times 10^5\ \text{N/m}$:

$$\text{DAF} = 1 + \sqrt{1 + \frac{2 k_{\text{catch}} h_{\text{drop}}}{W_{\text{drop}}}} = 3.88,\qquad F_{\text{arrest}} = W_{\text{drop}} \cdot \text{DAF} = 10,648.8\ \text{N}\ (\mathbf{10.65\ \text{kN}})$$

This peak shock reaction is **$7.24\times$** the `150 kg` (`1.47 kN`) `ACC-014` anchor datum, confirming that the passive catch-line must terminate into independent structural steel header embeds rather than unbacked M8 cavity-wall anchors (`SR-ARA-001`, `SR-ARA-003`).

## Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment acms-hardware --machine rail-arm01 --json
```

## Exclusions

Excludes 3D nonlinear frame/torsion FEA, articulated service-arm joint backlash and dynamic servo modeling, printed-concrete bond/shear laboratory characterization, quick-change wrist fatigue testing, formal overhead lifting-appliance code compliance, and physical validation.

<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# AN-MPG-009A: ACI 318-19 Slab Punching Shear, Concrete Anchor Breakout Cones & Baseplate Yield-Line Screen (OCE-MPG-01)

> **CONCEPT ONLY (`SIMULATED_UNREVIEWED`, `NOT_ASSESSED`, `UNREVIEWED`) — NOT FOR FOUNDATION CONSTRUCTION OR STRUCTURAL RELEASE.**
> This note documents the AI-assisted foundation concrete and baseplate concept screen implemented in `src/open_construction_equipment/mpg_foundation.py` (`oce mpg-foundation`). `DI-MPG-STR-001` and `LC-MPG-008` remain `TBD`, `foundationDesignStatus` is `"TBD"`, `physicalValidationPerformed` is `false`, `fabricationRelease` is `false`, and no geotechnical investigation or licensed PE foundation review has been performed.

## 1. Purpose and Live Coupling

`AN-MPG-009A` closes the concrete foundation analytical gap flagged in `hardware/mpg01/interface-control.md` (`IF-MPG-MEC-001`), `load-case-register.csv` (`LC-MPG-008`), and `AN-MPG-008A` (`TE-4` order-1 single point `BE_ANCHOR_OR_SLAB_PUNCHING_FAILURE`) by driving three concrete/steel screens live from `AN-MPG-006A` portal-frame baseplate reaction envelopes (`V, H, M`) and `AN-MPG-001A` empty-wind uplift:

1. **AISC Design Guide 1 Eccentric Baseplate Equilibrium & Yield-Line Thickness (`300 x 300 x 25 mm` A36 plate):** resolves exact small-moment full-bearing vs. large-moment anchor-tension rectangular-stress-block equilibrium across 5 load cases (`twoLevelBraced`, `twoLevelUnbracedSway`, `fourLevelTowerBraced`, `fourLevelTowerUnbracedSway`, `fourLevelBracedEmptyWindUplift`), verifying static force and moment residuals `< 1e-7 N` / `N*m`.
2. **ACI 318-19 Two-Way Slab Punching Shear (`100, 150, 200, 250 mm` slabs, $f'_c = 28\text{ MPa}$):** computes Table 22.6.5.2 nominal punching shear stress with size-effect factor $\lambda_s$ and Sec. 8.4.4.2.3 eccentric moment shear transfer $\gamma_v$ for both interior (4-sided) and edge (3-sided) column perimeters.
3. **ACI 318-19 Chapter 17 Concrete Anchor Breakout Cone Overlap, Pryout & Interaction (`4x M24 Class 8.8 @ 220 x 220 mm`):** evaluates cracked-concrete post-installed breakout ($k_c = 7.0$ SI, $\phi = 0.65$), overlapping $1.5 h_{ef}$ cone area ratios $A_{Nc}/A_{Nc0}$, edge-distance cracking factor $\psi_{ed,N}$ (`c_a1 = 150 mm`), concrete pryout and edge shear breakout, and Eq. 17.8.3 smooth $5/3$ tension-shear interaction across `150 / 200 / 250 mm` slabs (`h_ef = min(180 mm, h_slab - 50 mm)`).

## 2. Governing SI Equations

### 2.1 AISC Design Guide 1 Baseplate Equilibrium
For square baseplate $B \times N = 300 \times 300\text{ mm}$, anchor half-spacing $f = 110\text{ mm}$, and concrete bearing cap $q_{\max} = 12.0\text{ MPa}$ (matching `AN-MPG-001A`'s conservative bearing screen):
- Small moment ($P_u > 0$ and $e = M_u / P_u \le N/6$): trapezoidal bearing $q_{\text{toe/heel}} = \frac{P_u}{BN}(1 \pm 6e/N)$ and zero anchor tension.
- Large moment ($e > N/6$ or net uplift with $M_u > |P_u| f$): solve $Y^2 - 2(f + N/2) Y + \frac{2(P_u f + M_u)}{q_{\max} B} = 0$ for compression block length $Y$, giving $C_{\text{conc}} = q_{\max} B Y$ and tension-pair force $T_u = C_{\text{conc}} - P_u$.
- Required baseplate thickness: $t_{p,\text{req}} = \max\!\left(\sqrt{\frac{4 M_{pl,\text{comp}}}{\phi_b F_y}},\; \sqrt{\frac{4 M_{pl,\text{tens}}}{\phi_b F_y}}\right)$ with $\phi_b = 0.90$, $F_y = 250\text{ MPa}$.

### 2.2 ACI 318-19 Two-Way Punching Shear
With effective depth $d = h_{\text{slab}} - 45\text{ mm}$, size-effect factor $\lambda_s = \min(1.0, \sqrt{2 / (1 + 0.004 d)})$, $\phi_v = 0.75$, and square baseplate ($\beta_c = 1.0$):
- Nominal stress $v_c = \min\!\left(0.33,\; 0.17(1 + 2/\beta_c),\; 0.083(2 + \alpha_s d / b_0)\right)\lambda_s \lambda \sqrt{f'_c}$ (MPa; $\alpha_s = 40$ interior, $30$ edge).
- Eccentric demand: $v_u = \frac{\max(0, P_u)}{b_0 d} + \frac{\gamma_v M_u c_{AB}}{J_c} \le \phi_v v_c$.

### 2.3 ACI 318-19 Chapter 17 Anchor Group Breakout & Interaction
- Single-anchor basic breakout: $N_b = 7.0 \lambda_a \sqrt{f'_c} \, h_{ef}^{1.5}$ (N, with $f'_c$ in MPa and $h_{ef}$ in mm).
- Overlapping cone group capacity: $\phi N_{cbg} = 0.65 \frac{A_{Nc}}{A_{Nc0}} \psi_{ed,N} N_b$ compared against M24 Class 8.8 steel capacity $\phi N_{sa} = 0.75 n_t (0.75 F_u A_t)$.
- Shear capacity: minimum of 4-bolt steel shear ($\phi V_{sa}$), concrete pryout ($\phi V_{cpg} = 0.70 k_{cp} N_{cpg}$), and (for edge columns) concrete edge shear breakout ($\phi V_{cbg}$).
- Smooth interaction (Eq. 17.8.3): $\text{IR} = (N_{ua} / \phi N_n)^{5/3} + (V_{ua} / \phi V_n)^{5/3} \le 1.0$.

## 3. Reproduction

```sh
PYTHONPATH=src python3 -m open_construction_equipment mpg-foundation \
  --output-dir builds/analysis/mpg-foundation
```

Outputs written atomically to `builds/analysis/mpg-foundation/`:
- `result.json` (validated against `schemas/mpg-foundation-result.schema.json`)
- `DWG-MPG-09-foundation-slab-punching-and-anchor-cones.svg` (pure-ASCII 3-panel drawing)

## 4. Explicit Limitations and Exclusions

- Excludes site-specific geotechnical soil testing, subgrade modulus slab-on-grade bending, reinforcing steel detailing, and manufacturer ICC-ES adhesive/expansion anchor qualification curves.
- All concrete strength, cover, embedment, and edge-distance values are synthetic concept screening baselines with PE review pending.
- Passing this deterministic software screen never authorizes foundation pouring, drilling, anchor setting, or gantry erection.

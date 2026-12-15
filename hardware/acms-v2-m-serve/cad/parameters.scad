// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-SERVE (V2R) CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a stability certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 850;           // Holonomic robot retracted outer length along X including SF0 bumper (DI-V2R-ENV-L001 = 0.85 m)
overall_width_mm = 600;            // Holonomic robot outer width along Y including SF0 bumper (DI-V2R-ENV-W001 = 0.60 m)
overall_height_mm = 1400;          // Holonomic robot stowed overall height along Z with lift retracted (DI-V2R-ENV-H001 = 1.40 m)

chassis_height_mm = 260;           // Top elevation of low-CG 220 kg holonomic chassis deck above floor (mm)
wheel_diameter_mm = 160;           // Independent steer-drive swerve non-marking polyurethane wheel OD (mm)
wheel_width_mm = 65;               // Independent steer-drive swerve wheel tread width (mm)
bumper_thick_mm = 25;              // Wrap-around SF0 <=5 N tactile E-stop bumper radial thickness (mm)
wheel_x_half_mm = 275;             // Longitudinal half-wheelbase of 4 swerve pods (mm)
wheel_y_half_mm = 195;             // Lateral half-track of 4 swerve pods (mm)

scissor_max_lift_mm = 950;         // Maximum three-stage scissor-lift vertical elevation preview stroke (mm)
scissor_arm_len_mm = 560;          // Individual scissor-lift X-linkage arm pin-to-pin length (mm)
scissor_deck_base_z_mm = 650;      // Retracted underside elevation of upper service deck above floor (mm)
scissor_deck_thick_mm = 50;        // Structural upper service deck plate thickness (mm)

outrigger_extend_mm = 450;         // Deployable front outrigger forward stroke ahead of front axle (DI-V2R-OUT-001 = 0.45 m)
outrigger_y_offset_mm = 165;       // Lateral offset of twin front telescoping steel outrigger beams (mm)
outrigger_beam_w_mm = 54;          // Telescoping front outrigger square steel beam width (mm)
outrigger_pad_size_mm = 96;        // Drop-down front outrigger ground stabilizer pad square width (mm)

wrist_width_mm = 320;              // Forward 6-DOF compliant blind-mate wrist and manifold adapter plate width (mm)
wrist_height_mm = 320;             // Forward 6-DOF compliant blind-mate adapter plate height (mm)
battery_bay_l_mm = 290;            // Unified 1S 48 V / 5 kWh / 30 kg LFP battery brick bay length (mm)
battery_bay_w_mm = 350;            // Unified 48 V LFP battery brick bay width (mm)
battery_bay_h_mm = 165;            // Unified 48 V LFP battery brick bay height above chassis deck (mm)

core_length_mm = overall_length_mm - 2 * bumper_thick_mm;
core_width_mm = overall_width_mm - 2 * bumper_thick_mm;

// Kinematic preview fractions (0.0 = home stowed inside 850x600x1400 mm envelope, 1.0 = full deployment).
lift_frac = 0.0;                   // Three-stage scissor-lift vertical elevation fraction [0.0..1.0]
outrigger_frac = 0.0;              // Front telescoping outrigger extension and stabilizer jack drop fraction [0.0..1.0]
visual_detail = 24;                // Cylinder facet count ($fn)

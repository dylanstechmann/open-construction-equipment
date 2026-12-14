// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-CRAWLER-M2 (M2 / DD06-FLT-002) CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a stability certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 1100;      // Normative M2 length including wrap-around SF0 E-stop bumper (DI-AM2-ENV-L001)
overall_width_mm = 700;        // Normative M2 width (exact diagonal 1303.84 mm; DI-AM2-ENV-W001)
overall_height_mm = 1450;      // Retracted overall height clearing 2100 mm gallery ceiling (DI-AM2-ENV-H001)

chassis_height_mm = 260;       // Top elevation of low-CG tubular indoor crawler chassis deck (mm)
wheel_diameter_mm = 200;       // Compact gallery drive roller/sprocket outer diameter (mm)
wheel_width_mm = 80;           // Narrow gallery drive roller/track width (mm)
bumper_thick_mm = 30;          // Wrap-around SF0 <=5 N E-stop bumper ring radial thickness (mm)
track_length_mm = 920;         // Narrow gallery track runner frame length inside bumper (mm)
track_offset_y_mm = 240;       // Left/right track centerline lateral offset from machine centerline (mm)

mast_height_mm = 1180;         // Twin vertical UHMWPE manipulator mast column height atop chassis (mm)
mast_column_w_mm = 70;         // Square vertical mast column section width (mm)
mast_x_mm = 175;               // Forward longitudinal position of vertical mast column centerline (mm)
mast_spacing_y_mm = 320;       // Center-to-center lateral spacing between twin mast columns (mm)
carriage_height_mm = 240;      // Elevating manipulator carriage vertical height (mm)
coupler_reach_mm = 260;        // Extending cassette docking coupler forward stroke (mm)
mast_stroke_mm = 320;          // Vertical carriage travel stroke preview along mast (mm)

battery_bay_l_mm = 420;        // Rear-biased 48 V dock-chargeable LFP battery bay length (mm)
battery_bay_w_mm = 480;        // 48 V LFP battery bay width (mm)
battery_bay_h_mm = 320;        // 48 V LFP battery bay height atop chassis deck (mm)

visual_detail = 24;            // Cylinder facet count ($fn)

// Kinematic preview fractions (0.0 = home retracted inside 1100x700x1450 mm envelope, 1.0 = full extension).
mast_lift_frac = 0.0;          // Elevating manipulator carriage vertical travel fraction [0.0..1.0]
arm_reach_frac = 0.0;          // Extending cassette docking coupler forward reach fraction [0.0..1.0]

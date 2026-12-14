// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-CARRIER-01 CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a braking or steering specification.
// Units: mm (except axle_count, visual_detail, angles, and dimensionless preview fractions).
// All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 14000;      // Overall carrier length incl. front/rear E-stop bumpers (DI-ACR-ENV-L001)
overall_width_mm = 2500;        // Overall flatbed deck & rub-rail width (DI-ACR-ENV-W001)
overall_height_mm = 1100;       // Stowed height to top of corner twist-lock blocks (DI-ACR-ENV-H001)

spine_beam_h_mm = 280;          // Twin longitudinal HSS main spine beam depth (mm)
spine_beam_w_mm = 180;          // Twin longitudinal HSS main spine beam width (mm)
spine_half_spacing_mm = 540;    // Lateral centerline half-spacing of twin spine beams (900 mm inner gap)
spine_length_mm = 13200;        // Longitudinal twin spine length between end header plates (mm)
spine_bottom_z_mm = 430;        // Underside height of twin spine beams above ground plane (mm)

deck_length_mm = 13680;         // Lifting 4-segment flatbed deck length inside E-stop bumpers (mm)
deck_thick_mm = 160;            // Structural flatbed cassette deck thickness (mm)
deck_stowed_z_mm = 820;         // Stowed underside elevation of lifting deck (820 + 160 + 120 = 1100 mm)
rub_rail_h_mm = 70;             // Perimeter side rub-rail height above deck top (mm)
rub_rail_w_mm = 70;             // Perimeter side rub-rail width (mm)
deck_lift_stroke_mm = 100;      // 4-corner hydraulic deck-leveling vertical stroke (mm)

wheel_diameter_mm = 580;        // Bogie tire outer diameter (axle centerline z = 290 mm)
wheel_width_mm = 240;           // Bogie tire tread width (mm)
wheel_track_half_mm = 1080;     // Lateral half-track of wheel centerlines (outer tire at +-1200 mm)
axle_count = 4;                 // Number of steerable electric bogie axles (8 wheels total)
outer_axle_x_mm = 5400;         // Outer bogie axle longitudinal half-spacing (mm)
inner_axle_x_mm = 2000;         // Inner bogie axle longitudinal half-spacing (mm)
axle_beam_w_mm = 240;           // Bogie cross-axle structural housing width along X (mm)
axle_beam_h_mm = 140;           // Bogie cross-axle structural housing height along Z (mm)
motor_pod_d_mm = 240;           // 15 kW electric bogie traction motor pod diameter (mm)
motor_pod_l_mm = 460;           // 15 kW electric bogie traction motor + gearbox pod length (mm)

battery_box_l_mm = 1800;        // Under-slung 96 V / 30 kWh LFP battery enclosure length (mm)
battery_box_w_mm = 820;         // Under-slung 96 V / 30 kWh LFP battery enclosure width (mm)
battery_box_h_mm = 340;         // Under-slung 96 V / 30 kWh LFP battery enclosure height (mm)
battery_x_offset_mm = 3700;     // Longitudinal center offset of front/rear battery packs (mm)

inverter_l_mm = 860;            // 96 V dual-bogie traction inverter box length (mm)
inverter_w_mm = 360;            // 96 V dual-bogie traction inverter box width (mm)
inverter_h_mm = 280;            // 96 V dual-bogie traction inverter box height (mm)

hpu_l_mm = 1000;                // 10 kW leveling electro-hydraulic power pack length (mm)
hpu_w_mm = 380;                 // 10 kW leveling electro-hydraulic power pack width (mm)
hpu_h_mm = 310;                 // 10 kW leveling electro-hydraulic power pack height (mm)
manifold_l_mm = 680;            // Pilot-operated load-holding valve manifold length (mm)
manifold_w_mm = 340;            // Load-holding valve manifold width (mm)
manifold_h_mm = 240;            // Load-holding valve manifold height (mm)

cyl_x_offset_mm = 3700;         // Corner leveling cylinder longitudinal offset (clear of bogies)
cyl_y_offset_mm = 760;          // Corner leveling cylinder lateral offset outboard of spine beams
cyl_barrel_d_mm = 135;          // Hydraulic leveling cylinder outer barrel diameter (mm)
cyl_barrel_h_mm = 290;          // Hydraulic leveling cylinder barrel height (mm)
cyl_rod_d_mm = 60;              // Hydraulic leveling cylinder chrome rod diameter (mm)

twistlock_l_mm = 300;           // Positive mechanical twist-lock drop-latch housing length (mm)
twistlock_w_mm = 240;           // Positive mechanical twist-lock drop-latch housing width (mm)
twistlock_h_mm = 120;           // Total twist-lock block + lock cone height above deck (mm)
twistlock_x_mm = 6200;          // Corner twist-lock longitudinal offset (mm)
twistlock_y_mm = 1050;          // Corner twist-lock lateral offset (mm)

cabinet_l_mm = 560;             // PLC / safety-relay sealed enclosure length (mm)
cabinet_w_mm = 760;             // PLC / safety-relay sealed enclosure width (mm)
cabinet_h_mm = 280;             // PLC / safety-relay sealed enclosure height (mm)
sensor_bar_l_mm = 150;          // Front/rear +/-15 mm docking proximity sensor bar depth (mm)
sensor_bar_w_mm = 1400;         // Front/rear docking proximity sensor bar width (mm)
sensor_bar_h_mm = 130;          // Front/rear docking proximity sensor bar height (mm)
bumper_l_mm = 160;              // Hardwired compressible E-stop bumper depth along X (mm)
bumper_w_mm = 2240;             // Hardwired compressible E-stop bumper width along Y (mm)
bumper_h_mm = 180;              // Hardwired compressible E-stop bumper height along Z (mm)

max_outer_steer_deg = 22;       // Preview outer-axle steering angle at wheel_steer_frac = 1.0 (deg)
max_inner_steer_deg = 9;        // Preview inner-axle steering angle at wheel_steer_frac = 1.0 (deg)

// Kinematic preview fractions (0.0 = stowed straight, 1.0 = full lift / max counter-steer preview).
deck_lift_frac = 0.0;           // Lifting deck vertical preview fraction (0.0..1.0)
wheel_steer_frac = 0.0;         // Four-axle counter-steering bogie preview fraction (-1.0..1.0)
visual_detail = 24;

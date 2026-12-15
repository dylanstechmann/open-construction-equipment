// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-EARTH CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a ROPS/FOPS or braking certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 3400;          // Overall stowed length along X (matches DI-V2E-ENV-L001 = 3.4 m)
overall_width_mm = 1800;           // Outer track-to-track overall width along Y (matches DI-V2E-ENV-W001 = 1.8 m)
overall_height_mm = 2200;          // Overall stowed height to top of survey-truth mast (matches DI-V2E-ENV-H001 = 2.2 m)

track_length_mm = 2150;            // Elastomer/steel track pod ground-to-sprocket length along X (mm)
track_width_mm = 340;              // Individual track pod belt width along Y (mm)
track_height_mm = 640;             // Individual track pod height from ground z=0 to top grouser (mm)
track_center_x_mm = -80;           // Longitudinal center of track pods biased slightly rear for counterweight (mm)
track_center_y_mm = (overall_width_mm - track_width_mm) / 2;

chassis_length_mm = 2300;          // Welded steel lower chassis tub length along X (mm)
chassis_width_mm = 1040;           // Welded steel lower chassis tub width between tracks along Y (mm)
chassis_height_mm = 420;           // Lower chassis tub vertical structural depth (mm)
chassis_bottom_z_mm = 380;         // Chassis underbelly ground clearance above z=0 (mm)

battery_bay_l_mm = 960;            // Central 9-brick 48V/5kWh (45 kWh) LFP battery rack length along X (mm)
battery_bay_w_mm = 900;            // Central 9-brick LFP battery rack width along Y (mm)
battery_bay_h_mm = 480;            // Central 9-brick LFP battery rack height along Z (mm)

boom_length_mm = 1850;             // Twin HSS 180x100x8 mm cantilever chord length (matches AN-V2E-001A = 1.85 m)
boom_depth_mm = 180;               // Visual HSS boom outer section depth (mm)
boom_width_mm = 100;               // Visual HSS boom outer section width (mm)
boom_pivot_x_mm = -550;            // Rear tower boom pivot X coordinate (mm)
boom_pivot_z_mm = 1400;            // Rear tower boom pivot Z coordinate (mm)
boom_tip_dx_mm = 1750;             // Exact 35-12-37 Pythagorean chord horizontal span: sqrt(1750^2 + 600^2) = 1850 mm
boom_tip_dz_mm = -600;             // Exact 35-12-37 Pythagorean chord vertical drop at stowed home (mm)
boom_arm_y_mm = 560;               // Lateral centerline of each twin HSS boom arm (mm)

hopper_length_mm = 960;            // Rear inline NIR/XRF soil-assay jaw/hammer crusher hopper length along X (mm)
hopper_width_mm = 1120;            // Rear crusher hopper upper intake width along Y (mm)
hopper_height_mm = 1180;           // Crusher body + flared intake hopper + grate stack height (mm)

qa_plate_thick_mm = 75;            // Universal-style front quick-attach plate thickness along X (mm)
qa_plate_width_mm = 1060;          // Front quick-attach mounting plate width along Y (mm)
qa_plate_height_mm = 540;          // Front quick-attach mounting plate height along Z (mm)

auger_length_mm = 1150;            // Vertical helical-pile / earth-auger drive shaft + flighting length (mm)
auger_diameter_mm = 300;           // Helical-pile auger flighting outer diameter (mm)
auger_drive_dia_mm = 260;          // Planetary rotary helical-pile drive gearbox outer diameter (mm)

sensor_arch_top_z_mm = 1940;       // Unrated overhead dual-LiDAR sensor canopy deck top elevation (mm)

// Kinematic preview fractions (0.0 = stowed home matching 3400x1800x2200 mm, 1.0 = full stroke preview).
boom_lift_frac = 0.0;              // Twin HSS loader boom elevation preview (0.0 = stowed, 0.5 = mid-lift, 1.0 = raised)
auger_tilt_frac = 0.0;             // Front helical-pile rotary auger pitch preview (0.0 = vertical home, 1.0 = tilted)
visual_detail = 24;

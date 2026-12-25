// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-EXC-DEEP-01 CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a ROPS/FOPS or stability certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 6220;          // Overall stowed length along X (mm)
overall_width_mm = 2300;           // Outer track-to-track width along Y (mm)
overall_height_mm = 2750;          // Overall height to roof safety beacon along Z (mm)

track_length_mm = 3100;            // Crawler track pod length along X (mm)
track_width_mm = 460;              // Individual track shoe width along Y (mm)
track_height_mm = 720;             // Track pod height from ground z=0 (mm)
track_center_y_mm = 920;           // Lateral centerline of each track pod (mm)

carbody_length_mm = 2200;          // Undercarriage carbody span along X (mm)
carbody_width_mm = 1380;           // Undercarriage carbody clear width between tracks (mm)
carbody_height_mm = 360;           // Carbody vertical depth (mm)
slew_ring_dia_mm = 1200;           // Slew ring pedestal outer diameter (mm)
slew_ring_height_mm = 240;         // Slew ring pedestal vertical height (mm)

upper_deck_length_mm = 2900;       // Upper house slew deck length (mm)
upper_deck_width_mm = 2000;        // Upper house slew deck width (mm)
upper_deck_height_mm = 320;        // Upper house slew deck structural thickness (mm)

lfp_bay_length_mm = 1300;          // Rear 4x 30 kWh (120 kWh) LFP counterweight bay length (mm)
lfp_bay_width_mm = 1960;           // Rear 120 kWh LFP bay width (mm)
lfp_bay_height_mm = 960;           // Rear 120 kWh LFP bay height (mm)

cab_length_mm = 1300;              // Operator / supervisory canopy length (mm)
cab_width_mm = 900;                // Operator / supervisory canopy width (mm)
cab_height_mm = 1360;              // Operator / supervisory canopy height (mm)

max_dig_depth_mm = 4850;           // Rated deep-reach dig depth target (closes 3650 mm BUNKER-01 cut)
max_ground_reach_mm = 7200;        // Rated horizontal ground reach target (mm)
boom_lower_length_mm = 1400;       // Stowed lower boom horizontal segment length (mm)
boom_upper_length_mm = 1200;       // Stowed upper boom horizontal segment length (mm)
stick_length_mm = 1280;            // Stowed dipper stick vertical drop (mm)
bucket_width_mm = 680;             // 0.45 m^3 rock excavation bucket width (mm)

// Kinematic preview overrides (0.0 = stowed home matching catalog showroom envelope).
boom_lift_frac = 0.0;
slew_deg = 0.0;
visual_detail = 24;

// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-BATCHER-01 CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural silo sizing, NOT a pump specification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 4200;          // Batcher skid overall length along X (matches DI-ABT-ENV-L001 = 4.2 m)
overall_width_mm = 2200;           // Batcher skid overall width along Y (matches DI-ABT-ENV-W001 = 2.2 m)
overall_height_mm = 3600;          // Batcher skid overall height along Z (matches DI-ABT-ENV-H001 = 3.6 m)

skid_height_mm = 240;              // Heavy welded HSS base skid frame height (mm)
skid_beam_w_mm = 160;              // Skid perimeter HSS beam width (mm)
skid_deck_thick_mm = 30;           // Top skid steel deck plate thickness (mm)
column_size_mm = 160;              // Four-post vertical binder silo HSS column section (mm)

silo_diameter_mm = 1700;           // Vertical binder silo cylindrical shell diameter (mm)
silo_cyl_height_mm = 1850;         // Vertical binder silo cylindrical shell height (mm)
silo_cone_height_mm = 800;         // Vertical binder silo conical discharge hopper height (mm)
silo_outlet_d_mm = 340;            // Conical hopper bottom auger-boot outlet diameter (mm)
silo_center_x_mm = -1150;          // Longitudinal X center of binder silo assembly (mm)
silo_col_half_mm = 740;            // Half-spacing of 4 silo columns in X and Y (mm)
silo_cone_bottom_z_mm = 860;       // Elevation of silo cone outlet above pad datum (mm)
silo_flange_z_mm = silo_cone_bottom_z_mm + silo_cone_height_mm;

auger_tube_d_mm = 200;             // Inclined binder screw-auger tube outer diameter (mm)
auger_tube_len_mm = 1040;          // Inclined binder screw-auger tube length (mm)

mixer_diameter_mm = 760;           // Continuous paddle mixer drum outer diameter (mm)
mixer_length_mm = 1300;            // Continuous paddle mixer drum length along X (mm)
mixer_center_x_mm = 370;           // Longitudinal X center of continuous paddle mixer (mm)
mixer_center_y_mm = -360;          // Transverse Y center of continuous paddle mixer (mm)
mixer_saddle_h_mm = 180;           // AR400 wear-liner saddle height atop skid deck (mm)

pump_block_length_mm = 1100;       // Concrete pump block length along X (mm)
pump_block_width_mm = 520;         // Concrete pump block width along Y (mm)
pump_block_height_mm = 560;        // Concrete pump block height along Z (mm)
pump_center_x_mm = 370;            // Longitudinal X center of concrete pump assembly (mm)
pump_center_y_mm = 520;            // Transverse Y center of concrete pump assembly (mm)

hpu_length_mm = 720;               // 10 kW S-valve hydraulic power unit length (mm)
hpu_width_mm = 560;                // 10 kW S-valve hydraulic power unit width (mm)
hpu_height_mm = 520;               // 10 kW S-valve hydraulic power unit height (mm)

water_tank_length_mm = 900;        // Process water tank length along X (mm)
water_tank_width_mm = 700;         // Process water tank width along Y (mm)
water_tank_height_mm = 1250;       // Process water tank height along Z (mm)
washout_length_mm = 900;           // 2 m^3 enclosed washout bay length along X (mm)
washout_width_mm = 700;            // 2 m^3 enclosed washout bay width along Y (mm)
washout_height_mm = 820;           // 2 m^3 enclosed washout bay height along Z (mm)

chute_arm_len_mm = 1150;           // Articulated concrete discharge boom/chute length (mm)
plc_length_mm = 720;               // Gravimetric batching PLC cabinet length along X (mm)
plc_width_mm = 520;                // Gravimetric batching PLC cabinet width along Y (mm)
plc_height_mm = 960;               // Gravimetric batching PLC cabinet height along Z (mm)

// Kinematic preview fractions (0.0 = stowed/home, 1.0 = deployed/full revolution).
chute_deploy_frac = 0.0;           // Articulated concrete discharge chute deployment (0.0 = stowed, 1.0 = deployed)
mixer_rotor_frac = 0.0;            // Paddle mixer rotor angular preview fraction (0.0..1.0 = 0..360 deg)
visual_detail = 24;

// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-MPG-01 CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a lifting specification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

bay_count = 3;                 // 3 horizontal bays (2 lower occupied + 1 open vertical transfer lane)
level_count = 2;               // 2 vertical parking tiers (5 total stalls; scales height & upper tiers)

bay_pitch = 2600;              // Center-to-center bay width (mm)
frame_depth = 5500;            // Overall gantry depth across outer baseplates (mm; matches 5.5 m database)
baseplate_size = 300;          // Visual column baseplate footprint (mm)
baseplate_thick = 25;          // Visual baseplate thickness (mm)
column_y_half = (frame_depth - baseplate_size) / 2; // Front/rear column centerline half-spacing (2600 mm)
total_height = 4400;           // Baseline 2-level gantry height matching DI-MPG-ENV-H001 (4.4 m)
tier_height = 2110;            // Upper-pallet rest height (mm; 2110 - 60 = 2050 mm = 2.05 m lift stroke)
overhead_beam_height = 220;    // Visual header/tie beam height (mm)
column_size = 180;             // Visual HSS column section (mm)

pallet_width = 2200;           // Wheel-tray steel deck width (mm; clears 2420 mm clear bay width)
pallet_length = 4900;          // Wheel-tray steel deck length (mm; clears front/rear columns at +-2510 mm)
pallet_thick = 120;            // Visual deck depth (mm)
wheel_guard_height = 90;       // Side curb visual height (mm)
wheel_guard_thick = 55;        // Side curb visual width (mm)

cylinder_outer_d = 140;        // Visual 2:1 reeved hydraulic cylinder barrel diameter (mm)
cylinder_rod_d = 55;           // Visual 2:1 reeved hydraulic rod diameter (mm)
cylinder_barrel_h = 1325;      // Visual 2:1 reeved cylinder barrel height (mm; stroke = 1025 mm)
hpu_width = 720;               // Electro-hydraulic power pack envelope width (mm)
hpu_depth = 960;               // Electro-hydraulic power pack envelope depth (mm)
hpu_height = 1100;             // Electro-hydraulic power pack envelope height (mm)
hpu_gap_mm = 260;              // Side clearance from Bay 0 column line to HPU enclosure (mm)

guide_rail_width = 100;        // UHMWPE/steel floor shuttle guide rail width (mm)
guide_rail_height = 60;        // Floor shuttle rail height (mm; ground pallets rest cleanly at z = 60 mm)
chain_housing_width = 140;     // Roller-chain horizontal shuttle channel width (mm)
chain_housing_height = 55;     // Roller-chain channel height (mm; 5 mm clear below ground pallets)
latch_block_w = 120;           // Mechanical drop-latch visual width (mm)
latch_block_d = 140;           // Mechanical drop-latch visual depth (mm)
latch_block_h = 200;           // Mechanical drop-latch visual height (mm)

// Kinematic preview parameters (0.0 = home parked, 1.0 = full transfer travel).
// Puzzle sequence: first set shuttle_shift_frac = 1.0 (Ground Bay 1 shifts left into open Bay 0),
// then set lift_elevation_frac = 1.0 (Upper Bay 1 lowers cleanly into vacated Ground Bay 1).
shuttle_shift_frac = 0.0;      // Ground Bay 1 lateral shift into Bay 0 (0 = home Bay 1, 1 = shifted to Bay 0)
lift_elevation_frac = 0.0;     // Upper Bay 1 vertical descent preview (0 = raised, 1 = lowered into vacated Bay 1)
show_reference_vehicles = true;
show_subassembly_detail = true;
show_diagonal_bracing = true;  // Rear-plane HSS diagonal X-bracing (AN-MPG-006A & AN-MPG-009A)
show_c_box_bracing = true;     // Overhead roof diaphragm + outer side-wall HSS 80 X-bracing (AN-MPG-013A; 100% open front)
show_hpu_acoustic_shroud = true; // 50 mm baffled mineral-wool HPU acoustic shroud with louvers (AN-MPG-012A)
show_service_props = false;    // Optional paired HSS 80/60 maintenance props under Bay 1 (AN-MPG-010A)
visual_detail = 24;

// Detailed mechanical sub-assembly visualization parameters (mm; synced to AN-MPG-003A..013A).
pawl_pin_d = 30;               // Drop-latch alloy pivot pin diameter (mm)
pawl_body_w = 25;              // Drop-latch pawl arrest shear thickness (mm)
pawl_body_h = 40;              // Drop-latch pawl vertical arrest depth (mm)
pawl_overlap_mm = 80;          // Pallet arrest nose overlap engagement (mm)
pawl_air_gap_mm = 15;          // Nominal free-drop air gap above pawl striker (mm; LC-MPG-007)
sheave_wheel_d = 210;          // 2:1 chain-over-sheave pitch wheel diameter (mm)
sheave_pin_d = 35;             // 2:1 clevis double-shear alloy axle pin diameter (mm)
anchor_bolt_d = 24;            // M24 Class 8.8 baseplate corner anchor diameter (mm; LC-MPG-008)
anchor_spacing_mm = 220;       // Center-to-center corner anchor bolt spacing on 300 mm plate (mm)
hard_stop_buffer_w = 60;       // Shuttle runaway hard-stop bracket width (mm; AN-MPG-005A)
hard_stop_buffer_d = 140;      // Shuttle runaway hard-stop bracket depth (mm)
hard_stop_buffer_h = 140;      // Shuttle runaway hard-stop bracket height (mm)
curtain_post_size = 80;        // Front entry ISO 13855 light-curtain stanchion square width (mm)
curtain_post_h = 1850;         // Front entry ISO 13855 light-curtain post height (mm)
brace_tube_size = 75;          // Rear-plane diagonal X-bracing HSS tube width (mm; AN-MPG-006A)
chock_height_mm = 90;          // Bolted tire wheel-chock height passing SUV crash & seismic screen (mm; AN-MPG-007A)
chock_length_mm = 180;         // Bolted wheel-chock longitudinal footprint (mm)
chock_width_mm = 260;          // Bolted wheel-chock tire-track width (mm)
guide_shoe_h = 900;            // Vertical anti-jam guide-shoe carriage spacing (mm; B=0.807 < 1.0 at mu=0.30)
guide_shoe_w = 110;            // Guide-shoe carriage C-channel width (mm)
guide_shoe_d = 90;             // Guide-shoe carriage depth (mm)
guide_shoe_clearance_mm = 4;   // Nominal per-side guide clearance (mm; AN-MPG-007A)
slab_thickness_mm = 200;       // Concept industrial concrete slab cutaway thickness (mm; AN-MPG-009A)
anchor_embedment_mm = 150;     // Post-installed M24 effective embedment depth h_ef (mm; 1.5*h_ef = 225 mm cone)
service_prop_outer_w = 80;     // Paired telescoping service prop outer HSS 80x80x6.3 sleeve (mm; AN-MPG-010A)
service_prop_inner_w = 60;     // Paired telescoping service prop inner HSS 60x60x6.3 post (mm; AN-MPG-010A)
service_prop_pin_d = 20;       // Service prop AISI 4140 positive-lock height pin diameter (mm; AN-MPG-010A)
service_prop_plate_w = 200;    // Service prop 200x200x16 mm foot/head contact plate width (mm; AN-MPG-010A)
guide_slot_travel_mm = 28;     // Field-shimmed slotted vertical guide bracket total travel (+-14 mm; AN-MPG-010A)
hpu_isolator_height_mm = 40;   // Elastomeric vibration isolator pad height under 10 kW HPU skid (mm; AN-MPG-011A)
hpu_isolator_d = 90;           // Elastomeric HPU vibration isolator mount diameter (mm; AN-MPG-011A)
hpu_shroud_wall_mm = 50;       // Mineral-wool baffled HPU acoustic shroud wall thickness (mm; AN-MPG-012A)
hpu_shroud_height_mm = 1520;   // Full HPU acoustic shroud height enclosing tank + motor cowl (mm; AN-MPG-012A)
hpu_louver_free_area_mm2 = 220000; // Provided cooling louver free area (0.22 m^2 >= 0.1682 m^2 req; AN-MPG-012A)
c_box_brace_size = 80;         // Overhead roof diaphragm & outer side-wall HSS 80x80x6.3 X-bracing width (mm; AN-MPG-013A)

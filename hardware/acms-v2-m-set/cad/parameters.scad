// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-SET (V2S) CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a crane certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 15000;         // Baseline V0/V1 house-span gantry length along X (matches DI-V2S-ENV-L001 = 15.0 m)
overall_width_mm = 4000;           // Twin-truss gantry overall width along Y (matches DI-V2S-ENV-W001 = 4.0 m)
overall_height_mm = 5200;          // Baseline single-storey parked gantry height along Z (matches DI-V2S-ENV-H001 = 5.2 m)

truss_depth_mm = 1000;             // Open-web triangular truss chord centroid-to-centroid depth h (1.0 m baseline; 1.6 m for 22 m V2)
truss_width_mm = 900;              // Open-web triangular truss bottom chord center-to-center width (mm)
chord_od_mm = 88.9;                // Circular hollow section chord OD matching 3x CHS 88.9x5.0 mm (mm)
lacing_od_mm = 42;                 // Tubular Warren diagonal and bottom batten lacing outer diameter (mm)
truss_length_mm = 14800;           // Continuous twin-truss bridge span between end diaphragm plates (mm)
truss_center_y_mm = 1200;          // Lateral centerline offset of each parallel triangular truss from Y=0 (mm)
truss_bay_count = 10;              // Number of Warren lacing bays along 14.8 m truss bridge

mast_size_mm = 320;                // Square V4 core-climbing corner mast column section width (mm)
baseplate_size_mm = 700;           // Corner climbing mast anchor baseplate square footprint (mm)
baseplate_thick_mm = 35;           // Corner climbing mast anchor baseplate thickness (mm)
climbing_collar_h_mm = 560;        // Hydraulic jack-screw V4 climbing collar sleeve height (mm)
portal_beam_h_mm = 300;            // West/East transverse end-portal cross-beam structural depth (mm)
portal_beam_w_mm = 360;            // West/East transverse end-portal cross-beam longitudinal width (mm)

trolley_length_mm = 1800;          // Rolling twin-truss trolley carriage longitudinal length along X (mm)
trolley_travel_mm = 10800;         // Preview longitudinal trolley stroke centered inside 15.0 m span (mm)
head_height_mm = 1450;             // Combined quick-changer F-T ring and robotic setter head assembly height (mm)
hoist_stroke_mm = 1600;            // Preview telescoping Z-servo mast vertical descent stroke (mm)
head_home_bottom_z_mm = 2150;      // Parked home elevation of robotic setter head bottom above slab (mm)

plc_cabinet_w_mm = 720;            // Grounded 384 V DC power and motion PLC cabinet width along X (mm)
plc_cabinet_d_mm = 520;            // Grounded power and PLC cabinet depth along Y (mm)
plc_cabinet_h_mm = 1450;           // Grounded power and PLC cabinet height along Z (mm)
estop_post_h_mm = 1450;            // Independent perimeter E-stop and light-curtain corner post height (mm)
estop_post_size_mm = 100;          // Perimeter E-stop corner post square section (mm)

mast_x_half_mm = (overall_length_mm - baseplate_size_mm) / 2;
mast_y_half_mm = (overall_width_mm - baseplate_size_mm) / 2;
truss_bot_chord_z_mm = 4090;
truss_top_chord_z_mm = truss_bot_chord_z_mm + truss_depth_mm;

// Kinematic preview fractions (0.0 = home parked inside 15000x4000x5200 mm, 1.0 = full stroke preview).
trolley_x_frac = 0.0;              // Rolling trolley longitudinal position along truss [0.0 = west home, 0.5 = midspan, 1.0 = east]
hoist_z_frac = 0.0;                // Telescoping Z-servo mast descent fraction [0.0 = raised home, 1.0 = lowered placement]
visual_detail = 24;                // Cylinder facet count ($fn)

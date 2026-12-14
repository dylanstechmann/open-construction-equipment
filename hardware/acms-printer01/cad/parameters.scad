// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-PRINTER-01 CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structural sizing, NOT a print-cell certification.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 6000;          // Portal gantry overall length along X (matches DI-APR-ENV-L001 = 6.0 m)
overall_width_mm = 3000;           // Portal gantry overall width along Y (matches DI-APR-ENV-W001 = 3.0 m)
overall_height_mm = 4000;          // Portal gantry overall height along Z (matches DI-APR-ENV-H001 = 4.0 m)

column_size_mm = 180;              // Visual HSS square corner column width (mm)
baseplate_size_mm = 360;           // Visual square column anchor baseplate footprint (mm)
baseplate_thick_mm = 25;           // Visual column anchor baseplate thickness (mm)

rail_beam_h_mm = 220;              // Overhead longitudinal X-rail beam depth (mm)
rail_beam_w_mm = 160;              // Overhead longitudinal X-rail beam width (mm)
guide_strip_w_mm = 110;            // UHMWPE linear wear guide strip width atop X-rails (mm)
guide_strip_h_mm = 40;             // UHMWPE linear wear guide strip height atop X-rails (mm)
chain_housing_w_mm = 70;           // ANSI-80 roller-chain outer housing width (mm)
chain_housing_h_mm = 120;          // ANSI-80 roller-chain outer housing height (mm)

bridge_span_mm = 2820;             // Twin X-bridge transverse span across portal rails (mm)
bridge_beam_h_mm = 180;            // Twin X-bridge beam depth (mm)
bridge_beam_w_mm = 120;            // Twin X-bridge beam width (mm)
bridge_beam_pitch_mm = 520;        // Longitudinal center-to-center spacing of twin bridge beams (mm)
end_truck_len_mm = 900;            // Translating X-bridge end-truck length along X (mm)
bridge_travel_mm = 3800;           // Preview longitudinal X-bridge stroke centered inside gantry (mm)

z_mast_height_mm = 2400;           // Vertical Z-printhead mast structural height (mm)
z_mast_width_mm = 260;             // Vertical Z-printhead mast cross-section width (mm)
z_mast_stroke_mm = 600;            // Preview vertical Z-mast travel stroke (home top = 4000 mm)
z_mast_min_bottom_mm = 1000;       // Lowest Z-mast structural bottom elevation above slab (mm)
nozzle_diameter_mm = 60;           // Conceptual concrete bead extrusion nozzle diameter (mm)
extruder_height_mm = 340;          // Rotary concrete extruder housing height below Z-mast (mm)
nozzle_height_mm = 180;            // Tapered printhead nozzle length below extruder (mm)

plc_cabinet_w_mm = 520;            // Grounded 3-axis gantry PLC cabinet width along X (mm)
plc_cabinet_d_mm = 420;            // Grounded 3-axis gantry PLC cabinet depth along Y (mm)
plc_cabinet_h_mm = 1150;           // Grounded 3-axis gantry PLC cabinet height along Z (mm)
estop_post_h_mm = 1400;            // Perimeter E-stop and light-curtain corner post height (mm)
estop_post_size_mm = 90;           // Perimeter E-stop post square section (mm)

col_x_half_mm = (overall_length_mm - baseplate_size_mm) / 2;
col_y_half_mm = (overall_width_mm - baseplate_size_mm) / 2;
rail_bottom_z_mm = overall_height_mm - guide_strip_h_mm - rail_beam_h_mm;

// Kinematic preview fractions (0.0 = home parked, 1.0 = full stroke preview).
bridge_x_frac = 0.0;               // X-bridge longitudinal travel preview (0.0 = west home, 0.5 = mid-span, 1.0 = east)
z_mast_frac = 0.0;                 // Z-printhead mast vertical descent preview (0.0 = raised home, 1.0 = lowered print)
visual_detail = 24;

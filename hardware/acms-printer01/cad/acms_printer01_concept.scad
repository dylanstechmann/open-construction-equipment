// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-PRINTER-01 CONCEPT ENVELOPE ONLY (6.0 x 3.0 x 4.0 m Portal 3D Concrete Printer Gantry, DD04-MC-03).
// NOT fabrication CAD, NOT structurally validated, NOT a print-cell certification,
// and NOT a construction drawing. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

column_clear_h = rail_bottom_z_mm - baseplate_thick_mm;
bridge_x = (bridge_x_frac - 0.5) * bridge_travel_mm;
bridge_beam_z = rail_bottom_z_mm - bridge_beam_h_mm - 30;
z_mast_bottom_z = z_mast_min_bottom_mm + (1.0 - z_mast_frac) * z_mast_stroke_mm;

module corner_column_with_baseplate(cx, cy, sx) {
    // Grounded square anchor baseplate with corner anchor-bolt bosses.
    color("DarkSlateGray") {
        translate([cx - baseplate_size_mm / 2, cy - baseplate_size_mm / 2, 0])
            cube([baseplate_size_mm, baseplate_size_mm, baseplate_thick_mm]);
        for (bx = [-1, 1]) {
            for (by = [-1, 1]) {
                translate([cx + bx * (baseplate_size_mm / 2 - 45), cy + by * (baseplate_size_mm / 2 - 45), baseplate_thick_mm])
                    cylinder(d = 28, h = 24);
            }
        }
    }
    // Vertical HSS corner column seated atop baseplate up to X-rail underside.
    color("SlateGray")
        translate([cx - column_size_mm / 2, cy - column_size_mm / 2, baseplate_thick_mm - 2])
            cube([column_size_mm, column_size_mm, column_clear_h + 6]);
    // Diagonal X-Z corner knee brace stiffening column-to-X-rail portal joint (angled inward into span).
    color("SteelBlue")
        translate([cx - sx * (column_size_mm / 2 - 6), cy, rail_bottom_z_mm - 480])
            rotate([0, -sx * 45, 0])
                translate([-48, -55, -10])
                    cube([96, 110, 690]);
}

module portal_frame() {
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            corner_column_with_baseplate(sx * col_x_half_mm, sy * col_y_half_mm, sx);
        }
    }
    // Dual longitudinal overhead X-rails seated atop columns.
    for (sy = [-1, 1]) {
        ry = sy * col_y_half_mm;
        color("SteelBlue")
            translate([-overall_length_mm / 2, ry - rail_beam_w_mm / 2, rail_bottom_z_mm])
                cube([overall_length_mm, rail_beam_w_mm, rail_beam_h_mm]);
        // Sacrificial UHMWPE linear wear guide strips atop each X-rail.
        color("DarkOrange")
            translate([-(overall_length_mm - 320) / 2, ry - guide_strip_w_mm / 2, rail_bottom_z_mm + rail_beam_h_mm - 2])
                cube([overall_length_mm - 320, guide_strip_w_mm, guide_strip_h_mm + 2]);
        // ANSI-80 roller-chain drive housings along outer X-rail faces with end sprocket boxes.
        chain_y = ry + sy * (rail_beam_w_mm / 2 + chain_housing_w_mm / 2);
        color("DimGray")
            translate([-(overall_length_mm - 260) / 2, chain_y - chain_housing_w_mm / 2, rail_bottom_z_mm + 45])
                cube([overall_length_mm - 260, chain_housing_w_mm, chain_housing_h_mm]);
        color("OrangeRed") {
            for (sx = [-1, 1]) {
                translate([sx * col_x_half_mm - 80, chain_y - chain_housing_w_mm / 2 - 10, rail_bottom_z_mm + 20])
                    cube([160, chain_housing_w_mm + 20, 170]);
            }
        }
    }
    // West and East overhead end tie-beams spanning cleanly between inner X-rail faces.
    tie_clear_y = 2 * col_y_half_mm - rail_beam_w_mm;
    color("SteelBlue") {
        for (sx = [-1, 1]) {
            translate([sx * col_x_half_mm - column_size_mm / 2, -tie_clear_y / 2, rail_bottom_z_mm])
                cube([column_size_mm, tie_clear_y, rail_beam_h_mm]);
        }
    }
}

module translating_x_bridge() {
    // Underslung end trucks wrapping X-rails with top UHMWPE guide shoes and dual 5.5 kW VFD gearmotors.
    for (sy = [-1, 1]) {
        ry = sy * col_y_half_mm;
        // Top guide saddle riding on the UHMWPE strip (flush inside 4000 mm overall height).
        color("DeepSkyBlue")
            translate([bridge_x - end_truck_len_mm / 2, ry - rail_beam_w_mm / 2 - 20, rail_bottom_z_mm + rail_beam_h_mm + 5])
                cube([end_truck_len_mm, rail_beam_w_mm + 40, guide_strip_h_mm - 5]);
        // Inner vertical side cheek connecting top saddle down to twin bridge beams.
        cheek_y = ry - sy * (rail_beam_w_mm / 2 + 25);
        color("DodgerBlue")
            translate([bridge_x - end_truck_len_mm / 2, cheek_y - 25, bridge_beam_z - 10])
                cube([end_truck_len_mm, 50, (rail_bottom_z_mm + rail_beam_h_mm + 12) - (bridge_beam_z - 10)]);
        // Outer chain-drive engagement bracket tying into the ANSI-80 drive housing.
        outer_y = ry + sy * (rail_beam_w_mm / 2 + 20);
        color("DodgerBlue")
            translate([bridge_x - 160, outer_y - 20, rail_bottom_z_mm + 50])
                cube([320, 40, rail_beam_h_mm - 30]);
        // Dual 5.5 kW VFD travel gearmotor + gearbox on inner end-truck face.
        mot_y = ry - sy * (rail_beam_w_mm / 2 + 170);
        color("DarkOrange")
            translate([bridge_x - 190, mot_y, bridge_beam_z - 90])
                rotate([0, 90, 0])
                    cylinder(d = 210, h = 380);
        color("DarkSlateGray")
            translate([bridge_x - 240, mot_y - 95, bridge_beam_z - 185])
                cube([110, 190, 190]);
    }
    // Twin transverse X-bridge carriage beams spanning between end-truck cheeks.
    beam_clear_y = bridge_span_mm - 2 * (rail_beam_w_mm + 10);
    color("LightSkyBlue") {
        for (sx = [-1, 1]) {
            translate([bridge_x + sx * (bridge_beam_pitch_mm / 2) - bridge_beam_w_mm / 2, -beam_clear_y / 2, bridge_beam_z])
                cube([bridge_beam_w_mm, beam_clear_y, bridge_beam_h_mm]);
        }
    }
}

module z_printhead_mast_assembly() {
    // Central Z-mast guide trolley frame mounted cleanly between twin bridge beams.
    trolley_x_len = bridge_beam_pitch_mm + bridge_beam_w_mm + 40;
    trolley_y_w = z_mast_width_mm + 180;
    color("Gold")
        translate([bridge_x - trolley_x_len / 2, -trolley_y_w / 2, bridge_beam_z - 150])
            cube([trolley_x_len, trolley_y_w, bridge_beam_h_mm + 200]);
    // 2.2 kW vertical Z-mast drive gearmotor with fail-safe holding brake cap (inside 4000 mm height).
    color("DarkOrange")
        translate([bridge_x + 210, 0, bridge_beam_z + 120])
            cylinder(d = 180, h = 260);
    color("Crimson")
        translate([bridge_x + 210, 0, bridge_beam_z + 376])
            cylinder(d = 190, h = 74);
    // Translating vertical Z-printhead mast column with symmetric outer UHMWPE guide strips.
    color("Goldenrod")
        translate([bridge_x - z_mast_width_mm / 2, -z_mast_width_mm / 2, z_mast_bottom_z])
            cube([z_mast_width_mm, z_mast_width_mm, z_mast_height_mm]);
    color("DarkOrange") {
        for (sy = [-1, 1]) {
            strip_y = (sy > 0) ? (z_mast_width_mm / 2 - 2) : (-z_mast_width_mm / 2 - 16);
            translate([bridge_x - 35, strip_y, z_mast_bottom_z + 40])
                cube([70, 18, z_mast_height_mm - 80]);
        }
    }
    // Printhead rotary concrete extruder / auger housing suspended below Z-mast.
    color("DarkSlateGray")
        translate([bridge_x, 0, z_mast_bottom_z - extruder_height_mm])
            cylinder(d = 220, h = extruder_height_mm + 6);
    color("OrangeRed")
        translate([bridge_x - 160, -85, z_mast_bottom_z - extruder_height_mm + 70])
            cube([120, 170, 200]);
    // Tapered concrete bead extrusion nozzle (60 mm nominal conceptual orifice).
    color("Silver")
        translate([bridge_x, 0, z_mast_bottom_z - extruder_height_mm - nozzle_height_mm])
            cylinder(d1 = nozzle_diameter_mm, d2 = 150, h = nozzle_height_mm + 6);
    // Bead-profile laser sensor pod mounted beside nozzle collar.
    color("ForestGreen")
        translate([bridge_x + 125, -55, z_mast_bottom_z - extruder_height_mm - 40])
            cube([80, 110, 95]);
}

module controls_umbilical_and_safety() {
    // Grounded 3-axis gantry PLC controller cabinet on pedestal inside West-North bay edge (clear of column anchor baseplate).
    plc_x = -col_x_half_mm + baseplate_size_mm / 2 + plc_cabinet_w_mm / 2 + 20;
    plc_y = col_y_half_mm - plc_cabinet_d_mm / 2 + 40;
    color("RoyalBlue")
        translate([plc_x - plc_cabinet_w_mm / 2, plc_y - plc_cabinet_d_mm / 2, 320])
            cube([plc_cabinet_w_mm, plc_cabinet_d_mm, plc_cabinet_h_mm]);
    color("DarkSlateGray")
        translate([plc_x - plc_cabinet_w_mm / 2 + 30, plc_y - plc_cabinet_d_mm / 2 + 30, 0])
            cube([plc_cabinet_w_mm - 60, plc_cabinet_d_mm - 60, 320]);
    // Concrete umbilical standpipe and flush manifold at West-South corner.
    umb_x = -col_x_half_mm + column_size_mm / 2 + 140;
    umb_y = -col_y_half_mm;
    color("Teal") {
        translate([umb_x - 110, umb_y - 110, 0])
            cube([220, 220, 240]);
        translate([umb_x, umb_y, 240])
            cylinder(d = 110, h = 2300);
        translate([umb_x, umb_y, 2540])
            rotate([0, 60, 0])
                cylinder(d = 95, h = 650);
    }
    // Four perimeter E-stop and light-curtain corner posts grounded cleanly inside 6000x3000 clear of baseplates.
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            px = sx * (col_x_half_mm - baseplate_size_mm / 2 - 120);
            py = sy * (overall_width_mm / 2 - 80);
            color("DimGray")
                translate([px - 75, py - 75, 0])
                    cube([150, 150, 35]);
            color("Crimson")
                translate([px - estop_post_size_mm / 2, py - estop_post_size_mm / 2, 30])
                    cube([estop_post_size_mm, estop_post_size_mm, estop_post_h_mm - 30]);
            color("Gold")
                translate([px, py, estop_post_h_mm - 4])
                    cylinder(d = 80, h = 69);
        }
    }
}

module acms_printer01_concept() {
    portal_frame();
    translating_x_bridge();
    z_printhead_mast_assembly();
    controls_umbilical_and_safety();
}

acms_printer01_concept();

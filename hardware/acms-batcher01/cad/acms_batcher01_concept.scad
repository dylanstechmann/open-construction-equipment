// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-BATCHER-01 CONCEPT ENVELOPE ONLY (4.2 x 2.2 x 3.6 m Edge Batcher, Mixer & Concrete Pump Skid, DD04-MC-11).
// NOT fabrication CAD, NOT structurally validated, NOT a silo or pressure-vessel certification,
// and NOT a construction drawing. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

silo_col_h = silo_flange_z_mm - skid_height_mm;
silo_top_z = silo_flange_z_mm + silo_cyl_height_mm;
mixer_axis_z = skid_height_mm + mixer_saddle_h_mm + mixer_diameter_mm / 2;
east_zone_x0 = 1120;

module hss_skid_base_frame() {
    beam_h = skid_height_mm - skid_deck_thick_mm;
    color("DarkSlateGray") {
        // Two longitudinal perimeter HSS rails.
        for (sy = [-1, 1]) {
            translate([-overall_length_mm / 2, sy * (overall_width_mm / 2 - skid_beam_w_mm / 2) - skid_beam_w_mm / 2, 0])
                cube([overall_length_mm, skid_beam_w_mm, beam_h]);
        }
        // Transverse end and intermediate HSS cross-members.
        inner_y = overall_width_mm - 2 * skid_beam_w_mm;
        for (cx = [-overall_length_mm / 2 + skid_beam_w_mm / 2, -1150, -350, 370, 1080, overall_length_mm / 2 - skid_beam_w_mm / 2]) {
            translate([cx - skid_beam_w_mm / 2, -inner_y / 2, 0])
                cube([skid_beam_w_mm, inner_y, beam_h]);
        }
        // Four corner tie-down and lifting pad lugs.
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * (overall_length_mm / 2 - 120) - 90, sy * (overall_width_mm / 2 - 40) - 40, 0])
                    cube([180, 80, 45]);
            }
        }
    }
    // Welded steel skid top deck plate.
    color("SlateGray")
        translate([-overall_length_mm / 2, -overall_width_mm / 2, beam_h])
            cube([overall_length_mm, overall_width_mm, skid_deck_thick_mm]);
}

module silo_support_frame_and_shell() {
    // Four braced HSS silo support columns rising from skid deck to silo mounting flange ring.
    color("SlateGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([silo_center_x_mm + sx * silo_col_half_mm - column_size_mm / 2,
                           sy * silo_col_half_mm - column_size_mm / 2,
                           skid_height_mm])
                    cube([column_size_mm, column_size_mm, silo_col_h]);
            }
        }
    }
    // Diagonal bracing struts on West (-X) and North/South (+-Y) bays leaving East (+X) open for auger.
    color("SteelBlue") {
        // North and South side diagonal braces.
        for (sy = [-1, 1]) {
            by = sy * silo_col_half_mm;
            translate([silo_center_x_mm - silo_col_half_mm + 80, by - 40, skid_height_mm + 90])
                rotate([0, 45, 0])
                    cube([80, 80, 1720]);
            translate([silo_center_x_mm + silo_col_half_mm - 80, by - 40, skid_height_mm + 90])
                rotate([0, -45, 0])
                    translate([-80, 0, 0])
                        cube([80, 80, 1720]);
        }
        // West end cross-brace.
        translate([silo_center_x_mm - silo_col_half_mm - 40, -silo_col_half_mm + 80, skid_height_mm + 90])
            rotate([-45, 0, 0])
                cube([80, 80, 1720]);
    }
    // Bolted silo mounting flange ring frame at z = silo_flange_z_mm.
    ring_span = 2 * silo_col_half_mm + column_size_mm;
    color("SteelBlue") {
        translate([silo_center_x_mm - ring_span / 2, -ring_span / 2, silo_flange_z_mm - 80])
            cube([ring_span, ring_span, 80]);
    }
    // Conical hopper + cylindrical 30 t target binder silo shell.
    color("LightSteelBlue") {
        translate([silo_center_x_mm, 0, silo_cone_bottom_z_mm])
            cylinder(d1 = silo_outlet_d_mm, d2 = silo_diameter_mm, h = silo_cone_height_mm);
        translate([silo_center_x_mm, 0, silo_flange_z_mm])
            cylinder(d = silo_diameter_mm, h = silo_cyl_height_mm);
    }
    // Top silo stiffening ring, baghouse dust vent, pressure relief cap, and green level sensor pod.
    color("SlateGray")
        translate([silo_center_x_mm, 0, silo_top_z - 35])
            cylinder(d = silo_diameter_mm + 60, h = 45);
    color("DimGray")
        translate([silo_center_x_mm - 340, 260, silo_top_z])
            cylinder(d = 320, h = overall_height_mm - silo_top_z);
    color("ForestGreen")
        translate([silo_center_x_mm - 140, -140, silo_top_z])
            cube([280, 280, overall_height_mm - silo_top_z]);
    color("Crimson")
        translate([silo_center_x_mm + 360, -240, silo_top_z])
            cylinder(d = 180, h = overall_height_mm - silo_top_z);
}

module inclined_binder_auger() {
    // Silo discharge intake boot and support cradle grounded on skid deck.
    color("DarkSlateGray") {
        translate([silo_center_x_mm - 200, -200, skid_height_mm])
            cube([400, 400, silo_cone_bottom_z_mm - skid_height_mm]);
    }
    // 5.5 kW binder screw-auger feeder gearmotor mounted at lower intake tail.
    color("DarkOrange")
        translate([silo_center_x_mm - 480, 0, 680])
            rotate([0, 90, 0])
                cylinder(d = 250, h = 300);
    // Inclined steel screw-auger conveyor tube rising from silo boot to paddle mixer feed inlet.
    color("Silver")
        translate([silo_center_x_mm + 120, -100, 740])
            rotate([0, 64, -15])
                cylinder(d = auger_tube_d_mm, h = auger_tube_len_mm);
}

module paddle_mixer_assembly() {
    // AR400 wear-liner mounting saddle frame seated cleanly on skid deck.
    color("DarkSlateGray")
        translate([mixer_center_x_mm - mixer_length_mm / 2,
                   mixer_center_y_mm - mixer_diameter_mm / 2 - 40,
                   skid_height_mm])
            cube([mixer_length_mm, mixer_diameter_mm + 80, mixer_saddle_h_mm]);
    // Horizontal continuous paddle mixer cylindrical drum.
    color("Goldenrod")
        translate([mixer_center_x_mm - mixer_length_mm / 2, mixer_center_y_mm, mixer_axis_z])
            rotate([0, 90, 0])
                cylinder(d = mixer_diameter_mm, h = mixer_length_mm);
    // Top interlocked safety hopper grate and feed chute collar.
    color("Crimson")
        translate([mixer_center_x_mm - 420, mixer_center_y_mm - 260, mixer_axis_z + mixer_diameter_mm / 2 - 20])
            cube([840, 520, 110]);
    // 15 kW electric paddle mixer drive motor on South (-Y) side coupled to mixer gearbox.
    color("DarkOrange") {
        translate([mixer_center_x_mm - 260, mixer_center_y_mm - mixer_diameter_mm / 2 - 210, skid_height_mm + 200])
            rotate([0, 90, 0])
                cylinder(d = 320, h = 520);
    }
    color("DimGray")
        translate([mixer_center_x_mm - 220, mixer_center_y_mm - mixer_diameter_mm / 2 - 280, skid_height_mm])
            cube([440, 320, 220]);
    // Rotating paddle shaft & external index bar driven by mixer_rotor_frac (0..1 -> 0..360 deg).
    rotor_angle = mixer_rotor_frac * 360.0;
    color("Silver")
        translate([mixer_center_x_mm + mixer_length_mm / 2, mixer_center_y_mm, mixer_axis_z])
            rotate([rotor_angle, 0, 0]) {
                rotate([0, 90, 0])
                    cylinder(d = 120, h = 65);
                translate([35, -240, -25])
                    cube([30, 480, 50]);
            }
}

module concrete_pump_and_hpu() {
    // Mixer-to-pump wet mortar transfer chute bridging the aisle cleanly.
    color("SlateGray")
        translate([mixer_center_x_mm + 120, mixer_center_y_mm + mixer_diameter_mm / 2 - 20, skid_height_mm + 160])
            cube([420, (pump_center_y_mm - pump_block_width_mm / 2) - (mixer_center_y_mm + mixer_diameter_mm / 2) + 40, 340]);
    // Concrete pump cylinder block and S-valve hopper seated on skid deck.
    color("Gold")
        translate([pump_center_x_mm - pump_block_length_mm / 2,
                   pump_center_y_mm - pump_block_width_mm / 2,
                   skid_height_mm])
            cube([pump_block_length_mm, pump_block_width_mm, pump_block_height_mm]);
    // 15 kW concrete pump drive motor mounted cleanly along North (+Y) side.
    color("DarkOrange")
        translate([pump_center_x_mm - 280, pump_center_y_mm + pump_block_width_mm / 2 + 160, skid_height_mm + 190])
            rotate([0, 90, 0])
                cylinder(d = 320, h = 520);
    color("DimGray")
        translate([pump_center_x_mm - 240, pump_center_y_mm + pump_block_width_mm / 2 + 20, skid_height_mm])
            cube([440, 280, 200]);
    // Elevated service rack posts carrying the 10 kW S-valve HPU and directional valve manifold.
    rack_z = skid_height_mm + pump_block_height_mm + 80;
    color("DarkSlateGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([pump_center_x_mm + sx * 330 - 30, pump_center_y_mm + sy * 240 - 30, skid_height_mm])
                    cube([60, 60, rack_z - skid_height_mm]);
            }
        }
        translate([pump_center_x_mm - hpu_length_mm / 2 - 30, pump_center_y_mm - hpu_width_mm / 2 - 20, rack_z - 35])
            cube([hpu_length_mm + 60, hpu_width_mm + 40, 35]);
    }
    // 10 kW S-valve hydraulic power pack tank, electric motor, and directional load-holding manifold.
    color("ForestGreen")
        translate([pump_center_x_mm - hpu_length_mm / 2, pump_center_y_mm - hpu_width_mm / 2, rack_z])
            cube([hpu_length_mm, hpu_width_mm, hpu_height_mm]);
    color("Black")
        translate([pump_center_x_mm - 120, pump_center_y_mm, rack_z + hpu_height_mm])
            cylinder(d = 260, h = 260);
    color("DarkGoldenrod")
        translate([pump_center_x_mm + hpu_length_mm / 2 - 10, pump_center_y_mm - 160, rack_z + 120])
            cube([200, 320, 240]);
}

module water_washout_chute_and_controls() {
    // 3 m^3 process batching water tank on East-South deck with top fill cap and backflow riser.
    color("SteelBlue")
        translate([east_zone_x0, -1040, skid_height_mm])
            cube([water_tank_length_mm, water_tank_width_mm, water_tank_height_mm]);
    color("Silver")
        translate([east_zone_x0 + 180, -690, skid_height_mm + water_tank_height_mm])
            cylinder(d = 180, h = 110);
    // 2 m^3 enclosed alkaline-slurry washout settling bay on East-Center deck.
    color("Teal")
        translate([east_zone_x0, -280, skid_height_mm])
            cube([washout_length_mm, washout_width_mm, washout_height_mm]);
    color("DarkSlateGray")
        translate([east_zone_x0 + 60, -220, skid_height_mm + washout_height_mm])
            cube([washout_length_mm - 120, washout_width_mm - 120, 60]);
    // Gravimetric batching PLC cabinet and crimson hopper-grate / E-stop safety relay box on East-North.
    color("RoyalBlue")
        translate([east_zone_x0 + 80, 480, skid_height_mm])
            cube([plc_length_mm, plc_width_mm, plc_height_mm]);
    color("Crimson")
        translate([east_zone_x0 + 160, 530, skid_height_mm + plc_height_mm])
            cube([560, 420, 300]);
    color("Gold")
        translate([east_zone_x0 + 440, 740, skid_height_mm + plc_height_mm + 300])
            cylinder(d = 90, h = 75);
    // Articulated concrete discharge chute / boom arm pivoting cleanly with chute_deploy_frac.
    pivot_x = pump_center_x_mm + pump_block_length_mm / 2 - 40;
    pivot_y = pump_center_y_mm - 120;
    pivot_z = skid_height_mm + pump_block_height_mm + 700;
    yaw_deg = -75.0 * chute_deploy_frac;
    pitch_deg = -25.0 * chute_deploy_frac;
    color("DarkSlateGray")
        translate([pivot_x, pivot_y, skid_height_mm + pump_block_height_mm])
            cylinder(d = 150, h = 700);
    color("DarkOrange")
        translate([pivot_x, pivot_y, pivot_z])
            rotate([0, pitch_deg, yaw_deg]) {
                sphere(d = 170);
                rotate([0, 90, 0])
                    cylinder(d = 135, h = chute_arm_len_mm);
                translate([chute_arm_len_mm, 0, -180])
                    cylinder(d1 = 110, d2 = 145, h = 180);
            }
}

module acms_batcher01_concept() {
    hss_skid_base_frame();
    silo_support_frame_and_shell();
    inclined_binder_auger();
    paddle_mixer_assembly();
    concrete_pump_and_hpu();
    water_washout_chute_and_controls();
}

acms_batcher01_concept();

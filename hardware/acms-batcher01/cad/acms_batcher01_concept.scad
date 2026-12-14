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
        // Transverse end and intermediate HSS cross-members (4 mm overlap into rails for clean 2-manifold STL).
        inner_y = overall_width_mm - 2 * skid_beam_w_mm;
        for (cx = [-overall_length_mm / 2 + skid_beam_w_mm / 2, -1150, -350, 370, 1080, overall_length_mm / 2 - skid_beam_w_mm / 2]) {
            translate([cx - skid_beam_w_mm / 2, -inner_y / 2 - 4, 2])
                cube([skid_beam_w_mm, inner_y + 8, beam_h - 4]);
        }
        // Four corner tie-down and lifting pad lugs embedded cleanly into perimeter rail corners.
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([sx * (overall_length_mm / 2 - 120) - 90, sy * (overall_width_mm / 2 - 40) - 38, 2])
                    cube([180, 76, 45]);
            }
        }
    }
    // Welded steel skid top deck plate (overlaps rails by 4 mm for clean 2-manifold STL).
    color("SlateGray")
        translate([-overall_length_mm / 2, -overall_width_mm / 2, beam_h - 4])
            cube([overall_length_mm, overall_width_mm, skid_deck_thick_mm + 4]);
}

module silo_support_frame_and_shell() {
    // Four braced HSS silo support columns rising from skid deck to silo mounting flange ring.
    color("SlateGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([silo_center_x_mm + sx * silo_col_half_mm - column_size_mm / 2,
                           sy * silo_col_half_mm - column_size_mm / 2,
                           skid_height_mm - 4])
                    cube([column_size_mm, column_size_mm, silo_col_h + 8]);
            }
        }
    }
    // Diagonal bracing struts on West (-X) and North/South (+-Y) bays tying cleanly into opposite column inner faces, leaving East (+X) open for auger.
    brace_dx = 2 * (silo_col_half_mm - column_size_mm / 2) + 20;
    brace_dz = (silo_flange_z_mm - 80 - 40) - (skid_height_mm + 40);
    brace_ang = atan2(brace_dx, brace_dz);
    brace_len = sqrt(brace_dx * brace_dx + brace_dz * brace_dz);
    color("SteelBlue") {
        // North and South side diagonal X-braces.
        for (sy = [-1, 1]) {
            by = sy * silo_col_half_mm;
            translate([silo_center_x_mm - brace_dx / 2, by, skid_height_mm + 40])
                rotate([0, brace_ang, 0])
                    translate([-38, -36, 0])
                        cube([76, 72, brace_len]);
            translate([silo_center_x_mm + brace_dx / 2, by, skid_height_mm + 40])
                rotate([0, -brace_ang, 0])
                    translate([-38, -36, 0])
                        cube([76, 72, brace_len]);
        }
        // West end cross-brace.
        translate([silo_center_x_mm - silo_col_half_mm, -brace_dx / 2, skid_height_mm + 40])
            rotate([-brace_ang, 0, 0])
                translate([-36, -38, 0])
                    cube([72, 76, brace_len]);
        translate([silo_center_x_mm - silo_col_half_mm, brace_dx / 2, skid_height_mm + 40])
            rotate([brace_ang, 0, 0])
                translate([-36, -38, 0])
                    cube([72, 76, brace_len]);
    }
    // Bolted silo mounting flange ring frame at z = silo_flange_z_mm.
    ring_span = 2 * silo_col_half_mm + column_size_mm - 4;
    color("SteelBlue") {
        translate([silo_center_x_mm - ring_span / 2, -ring_span / 2, silo_flange_z_mm - 80])
            cube([ring_span, ring_span, 86]);
    }
    // Conical hopper + cylindrical 30 t target binder silo shell (4 mm overlap at flange seam).
    color("LightSteelBlue") {
        translate([silo_center_x_mm, 0, silo_cone_bottom_z_mm - 4])
            cylinder(d1 = silo_outlet_d_mm, d2 = silo_diameter_mm, h = silo_cone_height_mm + 8);
        translate([silo_center_x_mm, 0, silo_flange_z_mm - 4])
            cylinder(d = silo_diameter_mm, h = silo_cyl_height_mm + 4);
    }
    // Top silo stiffening ring, baghouse dust vent, pressure relief cap, and green level sensor pod.
    color("SlateGray")
        translate([silo_center_x_mm, 0, silo_top_z - 35])
            cylinder(d = silo_diameter_mm + 60, h = 45);
    color("DimGray")
        translate([silo_center_x_mm - 340, 260, silo_top_z - 6])
            cylinder(d = 320, h = overall_height_mm - silo_top_z + 6);
    color("ForestGreen")
        translate([silo_center_x_mm - 140, -140, silo_top_z - 6])
            cube([280, 280, overall_height_mm - silo_top_z + 6]);
    color("Crimson")
        translate([silo_center_x_mm + 360, -240, silo_top_z - 6])
            cylinder(d = 180, h = overall_height_mm - silo_top_z + 6);
}

module inclined_binder_auger() {
    // Silo discharge intake boot and support cradle grounded on skid deck.
    color("DarkSlateGray") {
        translate([silo_center_x_mm - 200, -200, skid_height_mm - 4])
            cube([400, 400, silo_cone_bottom_z_mm - skid_height_mm + 8]);
    }
    // 5.5 kW binder screw-auger feeder gearmotor mounted at lower intake tail.
    color("DarkOrange")
        translate([silo_center_x_mm - 480, 0, 680])
            rotate([0, 90, 0])
                cylinder(d = 250, h = 310);
    // Inclined steel screw-auger conveyor tube rising from silo boot to paddle mixer feed inlet.
    color("Silver")
        translate([silo_center_x_mm + 115, -100, 740])
            rotate([0, 64, -15])
                cylinder(d = auger_tube_d_mm, h = auger_tube_len_mm);
}

module paddle_mixer_assembly() {
    // AR400 wear-liner mounting saddle frame seated cleanly on skid deck (overlaps deck & drum for 2-manifold STL).
    color("DarkSlateGray")
        translate([mixer_center_x_mm - mixer_length_mm / 2 + 4,
                   mixer_center_y_mm - mixer_diameter_mm / 2 - 40,
                   skid_height_mm - 4])
            cube([mixer_length_mm - 8, mixer_diameter_mm + 80, mixer_saddle_h_mm + 24]);
    // Horizontal continuous paddle mixer cylindrical drum.
    color("Goldenrod")
        translate([mixer_center_x_mm - mixer_length_mm / 2, mixer_center_y_mm, mixer_axis_z])
            rotate([0, 90, 0])
                cylinder(d = mixer_diameter_mm, h = mixer_length_mm);
    // Top interlocked safety hopper grate and feed chute collar.
    color("Crimson")
        translate([mixer_center_x_mm - 420, mixer_center_y_mm - 260, mixer_axis_z + mixer_diameter_mm / 2 - 30])
            cube([840, 520, 120]);
    // 15 kW electric paddle mixer drive motor on South (-Y) side (strictly inside Y >= -1100 mm).
    color("DarkOrange") {
        translate([mixer_center_x_mm - 260, mixer_center_y_mm - mixer_diameter_mm / 2 - 180, skid_height_mm + 200])
            rotate([0, 90, 0])
                cylinder(d = 320, h = 520);
    }
    color("DimGray")
        translate([mixer_center_x_mm - 220, mixer_center_y_mm - mixer_diameter_mm / 2 - 336, skid_height_mm - 4])
            cube([440, 320, 224]);
    // Rotating paddle shaft & external index bar driven by mixer_rotor_frac (0..1 -> 0..360 deg).
    rotor_angle = mixer_rotor_frac * 360.0;
    color("Silver")
        translate([mixer_center_x_mm + mixer_length_mm / 2 - 6, mixer_center_y_mm, mixer_axis_z])
            rotate([rotor_angle, 0, 0]) {
                rotate([0, 90, 0])
                    cylinder(d = 120, h = 71);
                translate([38, -240, -25])
                    cube([30, 480, 50]);
            }
}

module concrete_pump_and_hpu() {
    // Mixer-to-pump wet mortar transfer chute bridging the aisle cleanly.
    color("SlateGray")
        translate([mixer_center_x_mm + 120, mixer_center_y_mm + mixer_diameter_mm / 2 - 24, skid_height_mm + 160])
            cube([420, (pump_center_y_mm - pump_block_width_mm / 2) - (mixer_center_y_mm + mixer_diameter_mm / 2) + 48, 340]);
    // Concrete pump cylinder block and S-valve hopper seated on skid deck.
    color("Gold")
        translate([pump_center_x_mm - pump_block_length_mm / 2,
                   pump_center_y_mm - pump_block_width_mm / 2,
                   skid_height_mm - 4])
            cube([pump_block_length_mm, pump_block_width_mm, pump_block_height_mm + 4]);
    // 15 kW concrete pump drive motor mounted cleanly along North (+Y) side (clear of pump block face for 2-manifold STL).
    color("DarkOrange")
        translate([pump_center_x_mm - 280, pump_center_y_mm + pump_block_width_mm / 2 + 164, skid_height_mm + 205])
            rotate([0, 90, 0])
                cylinder(d = 310, h = 520);
    color("DimGray")
        translate([pump_center_x_mm - 240, pump_center_y_mm + pump_block_width_mm / 2 - 4, skid_height_mm - 4])
            cube([440, 300, 190]);
    // Elevated service rack posts carrying the 10 kW S-valve HPU and directional valve manifold.
    rack_z = skid_height_mm + pump_block_height_mm + 80;
    color("DarkSlateGray") {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                translate([pump_center_x_mm + sx * 300 - 30, pump_center_y_mm + sy * 210 - 30, skid_height_mm - 4])
                    cube([60, 60, rack_z - skid_height_mm + 8]);
            }
        }
        translate([pump_center_x_mm - hpu_length_mm / 2 - 26, pump_center_y_mm - hpu_width_mm / 2 - 16, rack_z - 35])
            cube([hpu_length_mm + 52, hpu_width_mm + 32, 39]);
    }
    // 10 kW S-valve hydraulic power pack tank, electric motor, and West-side directional load-holding manifold (clear of East chute riser).
    color("ForestGreen")
        translate([pump_center_x_mm - hpu_length_mm / 2, pump_center_y_mm - hpu_width_mm / 2, rack_z - 4])
            cube([hpu_length_mm, hpu_width_mm, hpu_height_mm + 4]);
    color("Black")
        translate([pump_center_x_mm - 120, pump_center_y_mm, rack_z + hpu_height_mm - 6])
            cylinder(d = 260, h = 266);
    color("DarkGoldenrod")
        translate([pump_center_x_mm - hpu_length_mm / 2 - 190, pump_center_y_mm - 160, rack_z + 120])
            cube([200, 320, 240]);
}

module water_washout_chute_and_controls() {
    // 3 m^3 process batching water tank on East-South deck with top fill cap and backflow riser.
    color("SteelBlue")
        translate([east_zone_x0, -1040, skid_height_mm - 4])
            cube([water_tank_length_mm, water_tank_width_mm, water_tank_height_mm + 4]);
    color("Silver")
        translate([east_zone_x0 + 180, -690, skid_height_mm + water_tank_height_mm - 6])
            cylinder(d = 180, h = 116);
    // 2 m^3 enclosed alkaline-slurry washout settling bay on East-Center deck.
    color("Teal")
        translate([east_zone_x0, -280, skid_height_mm - 4])
            cube([washout_length_mm, washout_width_mm, washout_height_mm + 4]);
    color("DarkSlateGray")
        translate([east_zone_x0 + 60, -220, skid_height_mm + washout_height_mm - 4])
            cube([washout_length_mm - 120, washout_width_mm - 120, 64]);
    // Gravimetric batching PLC cabinet and crimson hopper-grate / E-stop safety relay box on East-North.
    color("RoyalBlue")
        translate([east_zone_x0 + 80, 480, skid_height_mm - 4])
            cube([plc_length_mm, plc_width_mm, plc_height_mm + 4]);
    color("Crimson")
        translate([east_zone_x0 + 160, 530, skid_height_mm + plc_height_mm - 4])
            cube([560, 420, 304]);
    color("Gold")
        translate([east_zone_x0 + 440, 740, skid_height_mm + plc_height_mm + 296])
            cylinder(d = 90, h = 79);
    // Articulated concrete discharge chute / boom arm (stowed nozzle strictly inside X <= 2100 mm and clear of HPU/manifold).
    pivot_x = pump_center_x_mm + pump_block_length_mm / 2 - 70;
    pivot_y = pump_center_y_mm - 120;
    pivot_z = skid_height_mm + pump_block_height_mm + 700;
    yaw_deg = -75.0 * chute_deploy_frac;
    pitch_deg = -25.0 * chute_deploy_frac;
    color("DarkSlateGray")
        translate([pivot_x, pivot_y, skid_height_mm + pump_block_height_mm - 8])
            cylinder(d = 150, h = 716);
    color("DarkOrange")
        translate([pivot_x, pivot_y, pivot_z])
            rotate([0, pitch_deg, yaw_deg]) {
                sphere(d = 170);
                rotate([0, 90, 0])
                    cylinder(d = 135, h = chute_arm_len_mm);
                translate([chute_arm_len_mm - 20, 0, -180])
                    cylinder(d1 = 110, d2 = 145, h = 190);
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

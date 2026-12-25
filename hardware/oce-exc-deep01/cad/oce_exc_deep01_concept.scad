// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-EXC-DEEP-01 CONCEPT ENVELOPE ONLY (10 t Class Deep-Reach Electric Excavator & Rock-Breaker Carrier).
// NOT fabrication CAD, NOT structurally validated, NOT a ROPS/FOPS or stability certification.
// Visualization envelope only.

include <parameters.scad>

// Inspection render modes via OpenSCAD -D: "full", "breaker_mode", "lfp_counterweight"
render_mode = "full";
$fn = visual_detail;

module excavator_undercarriage() {
    cx = -800;
    color("DarkSlateGray") {
        for (sy = [-1, 1]) {
            cy = sy * track_center_y_mm;
            translate([cx - track_length_mm / 2, cy - track_width_mm / 2, 0])
                cube([track_length_mm, track_width_mm, track_height_mm]);
        }
        // Carbody overlaps track pods by 20 mm laterally for watertight manifold union
        translate([cx - carbody_length_mm / 2, -(carbody_width_mm / 2 + 20), 360])
            cube([carbody_length_mm, carbody_width_mm + 40, carbody_height_mm]);
    }
    color("SlateGray") {
        translate([cx, 0, 710])
            cylinder(d = slew_ring_dia_mm, h = slew_ring_height_mm + 20);
    }
}

module lfp_counterweight_bay(origin_z = 1270) {
    color("ForestGreen") {
        translate([-2380, -lfp_bay_width_mm / 2, origin_z])
            cube([lfp_bay_length_mm - 20, lfp_bay_width_mm, lfp_bay_height_mm + 10]);
    }
    // 4 visible modular 30 kWh LFP service lids flush with overall_length_mm rear bound (X = -2400)
    color("DarkGreen") {
        for (i = [0 : 3]) {
            py = -760 + i * 440;
            translate([-2400, py, origin_z + 110])
                cube([30, 360, 740]);
        }
    }
}

module excavator_upper_house(use_breaker = false) {
    translate([-800, 0, 0])
        rotate([0, 0, slew_deg])
            translate([800, 0, 0]) {
                // Upper slew deck
                color("DimGray")
                    translate([-2400, -upper_deck_width_mm / 2, 955])
                        cube([upper_deck_length_mm, upper_deck_width_mm, upper_deck_height_mm + 10]);
                lfp_counterweight_bay(1270);
                // Left supervisory operator cab
                color("Goldenrod")
                    translate([-1050, -970, 1270])
                        cube([cab_length_mm, cab_width_mm, cab_height_mm + 10]);
                // Safety beacon & depth-sensor roof pod
                color("Crimson")
                    translate([-550, -670, 2630])
                        cube([300, 300, 120]);
                // Right 30 kW electro-hydraulic pump & cooling bay
                color("SteelBlue")
                    translate([-1050, 70, 1270])
                        cube([1300, 900, 890]);
                // Boom foot pivot pedestal (encloses [380, 0, 1800] pivot cleanly across full boom_lift_frac)
                color("DarkOrange")
                    translate([260, -220, 1270])
                        cube([250, 440, 590]);
                // Deep-reach boom + stick + bucket or hydraulic rock breaker
                translate([380, 0, 1800])
                    rotate([0, -boom_lift_frac * 28.0, 0])
                        translate([-380, 0, -1800]) {
                            color("Orange") {
                                translate([340, -180, 1720])
                                    cube([boom_lower_length_mm + 170, 360, 320]);
                                translate([1890, -160, 1660])
                                    cube([boom_upper_length_mm + 20, 320, 280]);
                            }
                            color("Gold")
                                translate([3090, -140, 550])
                                    cube([320, 280, stick_length_mm + 20]);
                            if (use_breaker) {
                                // 1,200 J Hydraulic Rock Breaker hammer body + moil point chisel
                                color("Firebrick")
                                    translate([3090, -220, 200])
                                        cube([420, 440, 370]);
                                color("Silver")
                                    translate([3300, 0, 0])
                                        cylinder(d1 = 90, d2 = 140, h = 210);
                            } else {
                                // 0.45 m^3 Rock excavation bucket
                                color("DarkSlateGray")
                                    translate([3100, -bucket_width_mm / 2, 0])
                                        cube([720, bucket_width_mm, 570]);
                            }
                        }
            }
}

if (render_mode == "lfp_counterweight") {
    translate([2400, 0, 0])
        lfp_counterweight_bay(0);
} else if (render_mode == "breaker_mode") {
    union() {
        excavator_undercarriage();
        excavator_upper_house(use_breaker = true);
    }
} else {
    union() {
        excavator_undercarriage();
        excavator_upper_house(use_breaker = false);
    }
}

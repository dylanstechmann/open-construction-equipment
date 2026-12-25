// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-MINE-UNDERGROUND-01 CONCEPT ENVELOPE ONLY (Compact Underground Hard-Rock Mining Suite).
// NOT fabrication CAD, NOT structurally/FOPS validated, NOT an MSHA mine certification.
// Visualization envelope only.

include <parameters.scad>

// Inspection modes via -D: "full", "jumbo_drill", "lhd_loader", "shotcrete_vent"
render_mode = "full";
$fn = visual_detail;

module mine_wheel(cx, cy, dia, width) {
    color("DarkSlateGray")
        translate([cx, cy, dia / 2])
            rotate([90, 0, 0])
                cylinder(d = dia, h = width, center = true);
}

module underground_jumbo_unit() {
    union() {
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                mine_wheel(sx * 1100, sy * 800, 800, 400);
            }
        }
        // Main articulated chassis overlaps wheel inner faces by 20 mm for manifold union
        color("SlateGray")
            translate([-1800, -620, 360])
                cube([3600, 1240, 490]);
        // Rear 90 kWh LFP swappable battery bay
        color("ForestGreen")
            translate([-1800, -590, 840])
                cube([1300, 1180, 810]);
        // Aux vent fan & multi-gas monitor pod atop battery bay
        color("DeepSkyBlue")
            translate([-1700, 0, 1880])
                rotate([0, 90, 0])
                    cylinder(d = 480, h = 1100);
        // Mounting cradle linking vent fan cylinder cleanly to battery bay
        color("DimGray")
            translate([-1500, -180, 1620])
                cube([700, 360, 260]);
        // FOPS canopy & operator control deck
        color("Goldenrod")
            translate([-510, -580, 840])
                cube([1520, 1160, 1360]);
        // Front 30 kW HPU & stabilizer console
        color("SteelBlue")
            translate([1000, -580, 840])
                cube([810, 1160, 720]);
        // Single articulated drill/bolter boom
        color("DarkOrange")
            translate([1800, -150, 1050])
                cube([1210, 300, 310]);
        // 3.2 m jumbo drill feed beam & bolting head
        color("Crimson")
            translate([1800, -170, 1350])
                cube([jumbo_feed_length_mm, 340, 400]);
    }
}

module underground_lhd_unit() {
    union() {
        for (sy = [-1, 1]) {
            mine_wheel(-1200, sy * 695, 840, 360);
            mine_wheel(900, sy * 695, 840, 360);
        }
        // Rear power-frame chassis + articulation hinge + front load-frame chassis
        color("SlateGray") {
            translate([-2300, -535, 360])
                cube([2320, 1070, 530]);
            translate([-10, -360, 360])
                cube([320, 720, 530]);
            translate([300, -535, 360])
                cube([1520, 1070, 530]);
        }
        // 90 kWh swappable LFP battery hood
        color("ForestGreen")
            translate([-2300, -510, 880])
                cube([1610, 1020, 880]);
        // Low-profile side-seated FOPS cab
        color("Goldenrod")
            translate([-700, -510, 880])
                cube([710, 1020, 970]);
        // Twin LHD lift arms
        color("Gold") {
            for (sy = [-1, 1]) {
                translate([400, sy * 420 - 80, 880])
                    cube([1420, 160, 400]);
            }
        }
        // 1.6 m^3 AR400 mucking bucket (grounded at z=0, overlaps arms/frame by 20 mm)
        color("DimGray")
            translate([1800, -lhd_bucket_width_mm / 2, 0])
                cube([1200, lhd_bucket_width_mm, 900]);
    }
}

module shotcrete_vent_skid() {
    union() {
        // Skid base runners & deck
        color("DarkSlateGray")
            translate([-shotcrete_skid_length_mm / 2, -shotcrete_skid_width_mm / 2, 0])
                cube([shotcrete_skid_length_mm, shotcrete_skid_width_mm, 240]);
        // Wet-mix shotcrete hopper & piston pump housing
        color("Goldenrod")
            translate([-1200, -580, 230])
                cube([1200, 1160, 1150]);
        // 12 m^3/s 600 mm auxiliary mine ventilation duct fan cradle & barrel
        color("SteelBlue")
            translate([100, -340, 230])
                cube([1100, 680, 480]);
        color("DeepSkyBlue")
            translate([50, 0, 980])
                rotate([0, 90, 0])
                    cylinder(d = vent_fan_dia_mm, h = 1200);
        // 5-gas (O2/CO/NO2/CH4/H2S) + Radon monitoring mast
        color("Crimson")
            translate([900, 420, 230])
                cube([260, 220, 1620]);
    }
}

if (render_mode == "jumbo_drill") {
    underground_jumbo_unit();
} else if (render_mode == "lhd_loader") {
    underground_lhd_unit();
} else if (render_mode == "shotcrete_vent") {
    shotcrete_vent_skid();
} else {
    translate([0, -2500, 0]) underground_jumbo_unit();
    translate([0, 200, 0]) underground_lhd_unit();
    translate([0, 2700, 0]) shotcrete_vent_skid();
}

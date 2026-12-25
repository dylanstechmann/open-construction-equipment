// SPDX-License-Identifier: CERN-OHL-S-2.0
// OCE-QUARRY-PLANT-01 CONCEPT ENVELOPE ONLY (Modular Surface Quarry & Spoil Processing Train).
// NOT fabrication CAD, NOT structurally validated, NOT an MSHA/OSHA guard certification.
// Visualization envelope only.

include <parameters.scad>

// Inspection modes via -D: "full", "rock_drill", "jaw_crusher", "sec_crusher", "screener_washer", "stacker_conveyor"
render_mode = "full";
$fn = visual_detail;

module tracked_base(track_l, track_w, track_h, track_cy, frame_l, frame_w, frame_h, frame_z0) {
    color("DarkSlateGray") {
        for (sy = [-1, 1]) {
            translate([-track_l / 2, sy * track_cy - track_w / 2, 0])
                cube([track_l, track_w, track_h]);
        }
        // Frame overlaps tracks slightly for clean manifold union
        translate([-frame_l / 2, -(frame_w / 2 + 25), frame_z0])
            cube([frame_l, frame_w + 50, frame_h]);
    }
}

module rock_drill_unit() {
    union() {
        tracked_base(2600, 400, 600, 850, 2600, 1300, 310, 400);
        color("ForestGreen")
            translate([-1300, -620, 700])
                cube([1300, 1240, 1110]);
        color("SteelBlue")
            translate([-10, -620, 700])
                cube([1210, 1240, 1010]);
        color("Crimson")
            translate([-870, -300, 1800])
                cube([440, 600, 360]);
        color("Orange")
            translate([1190, -160, 1000])
                cube([920, 320, 300]);
        color("DarkOrange")
            translate([2100, -180, 0])
                cube([320, 360, drill_mast_height_mm]);
        color("Firebrick")
            translate([2410, -170, 1880])
                cube([250, 340, 640]);
    }
}

module jaw_crusher_unit() {
    union() {
        tracked_base(4600, 440, 700, 980, 5600, 1520, 510, 400);
        color("Goldenrod")
            translate([-2800, -900, 900])
                cube([1910, 1800, 1900]);
        color("DarkOrange")
            translate([-900, -780, 900])
                cube([1510, 1560, 1800]);
        color("SlateGray") {
            for (sy = [-1, 1]) {
                translate([-150, sy * 900, 1800])
                    rotate([90, 0, 0])
                        cylinder(d = jaw_flywheel_dia_mm, h = 280, center = true);
            }
        }
        color("ForestGreen")
            translate([600, -760, 900])
                cube([1410, 1520, 1210]);
        color("Crimson")
            translate([1050, -400, 2100])
                cube([500, 800, 400]);
        color("DimGray")
            translate([2000, -400, 1280])
                cube([1400, 800, 350]);
        color("SteelBlue")
            translate([2300, -440, 1620])
                cube([800, 880, 440]);
    }
}

module sec_crusher_unit() {
    union() {
        tracked_base(3800, 440, 680, 950, 4800, 1460, 490, 380);
        color("Goldenrod")
            translate([-2400, -750, 860])
                cube([1620, 1500, 1800]);
        color("DarkOrange")
            translate([-50, 0, 855])
                cylinder(d = sec_chamber_dia_mm, h = 1810);
        color("Silver")
            translate([-50, 0, 2655])
                cylinder(d1 = 920, d2 = 760, h = 295);
        color("ForestGreen")
            translate([680, -720, 860])
                cube([1720, 1440, 1200]);
        color("DimGray")
            translate([2390, -360, 980])
                cube([510, 720, 440]);
    }
}

module screener_washer_unit() {
    union() {
        tracked_base(4200, 440, 640, 980, 5600, 1520, 450, 360);
        color("Goldenrod")
            translate([-2800, -900, 800])
                cube([1510, 1800, 2000]);
        color("SteelBlue")
            translate([-1300, -740, 800])
                cube([2410, 1480, 410]);
        color("DeepSkyBlue")
            translate([-1300, -800, 1200])
                cube([2410, 1600, 1510]);
        color("SkyBlue")
            translate([-1200, -700, 2700])
                cube([2200, 1400, 400]);
        color("ForestGreen")
            translate([1100, -740, 800])
                cube([1700, 1480, 1300]);
        color("SlateGray") {
            for (sy = [-1, 1]) {
                translate([-500, sy * 980 - 200, 1380])
                    cube([800, 420, 340]);
            }
        }
    }
}

module stacker_conveyor_unit() {
    union() {
        translate([-2200, 0, 0])
            tracked_base(2400, 400, 600, 880, 2200, 1360, 310, 400);
        color("DimGray")
            translate([-4200, -600, 0])
                cube([600, 1200, 710]);
        color("Goldenrod")
            translate([-4500, -700, 700])
                cube([1210, 1400, 910]);
        color("SlateGray")
            translate([-1700, -550, 700])
                cube([410, 1100, 1310]);
        color("SteelBlue") {
            translate([-3300, -480, 1200])
                cube([1620, 960, 400]);
            translate([-1310, -480, 1800])
                cube([2420, 960, 410]);
            translate([1090, -480, 2200])
                cube([2420, 960, 410]);
        }
        color("Crimson")
            translate([3490, -500, 2500])
                cube([1210, 1000, 600]);
    }
}

if (render_mode == "rock_drill") {
    rock_drill_unit();
} else if (render_mode == "jaw_crusher") {
    jaw_crusher_unit();
} else if (render_mode == "sec_crusher") {
    sec_crusher_unit();
} else if (render_mode == "screener_washer") {
    screener_washer_unit();
} else if (render_mode == "stacker_conveyor") {
    stacker_conveyor_unit();
} else {
    // Inline pit-to-stockpile layout
    translate([1600, 0, 0]) rock_drill_unit();
    translate([7500, 0, 0]) jaw_crusher_unit();
    translate([14200, 0, 0]) sec_crusher_unit();
    translate([20700, 0, 0]) screener_washer_unit();
    translate([28800, 0, 0]) stacker_conveyor_unit();
}

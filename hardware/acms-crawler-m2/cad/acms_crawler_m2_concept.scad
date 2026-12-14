// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-CRAWLER-M2 (M2 / DD06-FLT-002) CONCEPT ENVELOPE ONLY.
// NOT fabrication CAD, NOT structurally validated, NOT a stability proof,
// and NOT an autonomous hardware release. Visualization envelope only.
// Preserves surfaced R0 corpus contradictions ENG-C03 and ENG-C07 unmodified.

include <parameters.scad>

$fn = visual_detail;

core_l = overall_length_mm - 2 * bumper_thick_mm;
core_w = overall_width_mm - 2 * bumper_thick_mm;
deck_thick = 75;
deck_z0 = chassis_height_mm - deck_thick;
axle_z = wheel_diameter_mm / 2;
axle_x = (track_length_mm - wheel_diameter_mm) / 2;
mast_top_z = chassis_height_mm + mast_height_mm;
crown_h = max(10, overall_height_mm - mast_top_z);

module track_undercarriage() {
    // Four compact drive rollers/sprockets touching z = 0 plus narrow gallery track runner frames.
    for (sy = [-1, 1]) {
        ty = sy * track_offset_y_mm;
        // Continuous polymer-shod track runner side frame linking front and rear axles.
        color("DarkSlateGray") {
            translate([-track_length_mm / 2 + wheel_diameter_mm / 2, ty - (wheel_width_mm + 24) / 2, 18])
                cube([track_length_mm - wheel_diameter_mm, wheel_width_mm + 24, wheel_diameter_mm - 24]);
            // Ground-contact UHMWPE runner shoe spanning between rollers at z = 0..18 mm.
            translate([-axle_x, ty - wheel_width_mm / 2, 0])
                cube([2 * axle_x, wheel_width_mm, 18]);
        }
        // Front and rear drive/idler rollers seated cleanly on gallery floor (z = 0..wheel_diameter_mm).
        for (sx = [-1, 1]) {
            color("DimGray")
                translate([sx * axle_x, ty, axle_z])
                    rotate([90, 0, 0])
                        cylinder(d = wheel_diameter_mm, h = wheel_width_mm, center = true);
            // Inner drive hub and spring-applied holding brake drum.
            color("Silver")
                translate([sx * axle_x, ty - sy * (wheel_width_mm / 2 + 18), axle_z])
                    rotate([90, 0, 0])
                        cylinder(d = wheel_diameter_mm * 0.56, h = 36, center = true);
        }
        // Upper bolster brackets rigidly tying track frames to chassis deck underside.
        color("SlateGray")
            translate([-track_length_mm / 2 + 90, ty - 45, wheel_diameter_mm - 16])
                cube([track_length_mm - 180, 90, deck_z0 - (wheel_diameter_mm - 16) + 4]);
    }
}

module crawler_chassis_and_bumper() {
    // Low-CG tubular indoor crawler chassis deck.
    color("SlateGray")
        translate([-core_l / 2, -core_w / 2, deck_z0])
            cube([core_l, core_w, deck_thick]);

    // Front and rear gallery pinch proximity sensor arrays recessed behind bumper face.
    color("ForestGreen") {
        for (sx = [-1, 1]) {
            translate([sx * (core_l / 2 - 4) - 12, -200, deck_z0 + 18])
                cube([24, 400, 44]);
        }
    }

    // Wrap-around SF0 <=5 N pressure-sensitive E-stop bumper ring (outer plan = 1100 x 700 mm).
    bumper_z0 = deck_z0 - 12;
    bumper_h = deck_thick + 8;
    color("OrangeRed") {
        // Front and rear bumper rails.
        translate([core_l / 2, -core_w / 2, bumper_z0])
            cube([bumper_thick_mm, core_w, bumper_h]);
        translate([-overall_length_mm / 2, -core_w / 2, bumper_z0])
            cube([bumper_thick_mm, core_w, bumper_h]);
        // Left and right side bumper rails.
        translate([-core_l / 2, core_w / 2, bumper_z0])
            cube([core_l, bumper_thick_mm, bumper_h]);
        translate([-core_l / 2, -overall_width_mm / 2, bumper_z0])
            cube([core_l, bumper_thick_mm, bumper_h]);
        // Four corner bumper caps closing the perimeter cleanly.
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                cx = (sx > 0) ? (core_l / 2) : (-overall_length_mm / 2);
                cy = (sy > 0) ? (core_w / 2) : (-overall_width_mm / 2);
                translate([cx, cy, bumper_z0])
                    cube([bumper_thick_mm, bumper_thick_mm, bumper_h]);
            }
        }
    }
}

module battery_and_dock_bay() {
    // Rear-biased 48 V dock-chargeable LFP battery enclosure (TBD indoor pack; excludes 96 V CTL-01).
    bat_x0 = -core_l / 2 + 45;
    color("DarkSlateGray")
        translate([bat_x0, -battery_bay_w_mm / 2, chassis_height_mm])
            cube([battery_bay_l_mm, battery_bay_w_mm, battery_bay_h_mm - 20]);
    color("SeaGreen")
        translate([bat_x0 + 8, -battery_bay_w_mm / 2 + 8, chassis_height_mm + battery_bay_h_mm - 20])
            cube([battery_bay_l_mm - 16, battery_bay_w_mm - 16, 20]);

    // Rear 48 V / 10 A dock contact shoes and underside inductive/conductive dock shoe plate.
    color("Goldenrod") {
        for (sy = [-1, 1]) {
            translate([bat_x0 - 38, sy * 75 - 28, chassis_height_mm + 45])
                cube([38, 56, 95]);
        }
        // Underside dock alignment shoe below chassis deck (40 mm ground clearance).
        translate([bat_x0 + 60, -140, 48])
            cube([240, 280, deck_z0 - 48]);
    }

    // Side-mounted lockable LOTO rotary main disconnect switch box.
    color("Gold")
        translate([bat_x0 + 60, battery_bay_w_mm / 2, chassis_height_mm + 90])
            cube([95, 34, 95]);
    color("Crimson")
        translate([bat_x0 + 107, battery_bay_w_mm / 2 + 34, chassis_height_mm + 137])
            rotate([-90, 0, 0])
                cylinder(d = 46, h = 18);
}

module controls_and_sf0_pods() {
    // Mounted cleanly atop the 48 V LFP bay: SF1 PLC/twin node (+Y) and independent SF0 safety pod (-Y).
    pod_x0 = -core_l / 2 + 70;
    pod_z0 = chassis_height_mm + battery_bay_h_mm;
    pod_l = 320;
    pod_w = 210;
    pod_h = 210;

    // Open-source SF1 autonomy & digital-twin controller cabinet.
    color("RoyalBlue")
        translate([pod_x0, 20, pod_z0])
            cube([pod_l, pod_w, pod_h]);

    // Independent hardwired SF0 safety relay & holding-brake cabinet.
    color("Crimson")
        translate([pod_x0, -20 - pod_w, pod_z0])
            cube([pod_l, pod_w, pod_h]);

    // Dual top-mounted mushroom E-stop buttons on the SF0 safety pod.
    for (dx = [80, 240]) {
        color("Gold")
            translate([pod_x0 + dx, -20 - pod_w / 2, pod_z0 + pod_h])
                cylinder(d = 64, h = 18);
        color("Red")
            translate([pod_x0 + dx, -20 - pod_w / 2, pod_z0 + pod_h + 18])
                cylinder(d = 54, h = 28);
    }
}

module manipulator_mast_and_rack() {
    half_span_y = mast_spacing_y_mm / 2;
    // Twin vertical mast columns seated on chassis deck up to mast_top_z.
    for (sy = [-1, 1]) {
        my = sy * half_span_y;
        color("SteelBlue")
            translate([mast_x_mm - mast_column_w_mm / 2, my - mast_column_w_mm / 2, chassis_height_mm])
                cube([mast_column_w_mm, mast_column_w_mm, mast_height_mm]);
        // Forward UHMWPE linear wear guide strip bolted to each mast column.
        color("DarkOrange")
            translate([mast_x_mm + mast_column_w_mm / 2, my - 24, chassis_height_mm + 20])
                cube([18, 48, mast_height_mm - 40]);
        // Rear diagonal-stepped gusset brace tying mast column to chassis behind battery bay.
        color("SlateGray")
            translate([mast_x_mm - mast_column_w_mm / 2 - 110, my - 20, chassis_height_mm])
                cube([110, 40, 260]);
    }
    // Top mast cross-head crown reaching exact overall_height_mm = 1450 mm.
    color("SteelBlue")
        translate([mast_x_mm - mast_column_w_mm / 2, -half_span_y - mast_column_w_mm / 2, mast_top_z])
            cube([mast_column_w_mm + 24, mast_spacing_y_mm + mast_column_w_mm, crown_h]);

    // Central vertical lift leadscrew rod and compact base drive motor.
    color("Silver")
        translate([mast_x_mm, 0, chassis_height_mm + 90])
            cylinder(d = 28, h = mast_height_mm - 90);
    color("DimGray")
        translate([mast_x_mm - 55, -55, chassis_height_mm])
            cube([110, 110, 95]);

    // Vertical toothed rack for positive mechanical anti-drop latch pawl (inner right mast face).
    rack_y = -half_span_y + mast_column_w_mm / 2;
    color("DimGray")
        translate([mast_x_mm - 16, rack_y, chassis_height_mm + 80])
            cube([32, 18, mast_height_mm - 160]);
    for (rz = [chassis_height_mm + 120 : 80 : mast_top_z - 120]) {
        color("LightSlateGray")
            translate([mast_x_mm - 16, rack_y + 18, rz])
                cube([32, 14, 28]);
    }
}

module elevating_carriage_and_coupler() {
    lift_z = chassis_height_mm + 190 + mast_lift_frac * mast_stroke_mm;
    ext_x = arm_reach_frac * coupler_reach_mm;
    half_span_y = mast_spacing_y_mm / 2;
    car_x0 = mast_x_mm + mast_column_w_mm / 2 + 18;
    car_d = 120;
    car_w = mast_spacing_y_mm + mast_column_w_mm + 40;

    // Elevating manipulator carriage body sliding on UHMWPE mast rails.
    color("LightSteelBlue")
        translate([car_x0, -car_w / 2, lift_z])
            cube([car_d, car_w, carriage_height_mm]);

    // Side UHMWPE wrap-around guide shoes hugging both mast columns.
    color("DarkOrange") {
        for (sy = [-1, 1]) {
            translate([mast_x_mm - mast_column_w_mm / 2 - 12, sy * half_span_y - mast_column_w_mm / 2 - 12, lift_z + 20])
                cube([mast_column_w_mm + 30, mast_column_w_mm + 24, carriage_height_mm - 40]);
        }
    }

    // Positive gravity-biased mechanical drop-latch pawl riding with carriage into mast rack.
    color("Crimson")
        translate([mast_x_mm - 20, -half_span_y + mast_column_w_mm / 2 + 14, lift_z + carriage_height_mm / 2 - 36])
            cube([44, 52, 72]);

    // Extending blind-mate cassette docking coupler fork (retracted nose at x = 515 mm <= 550 mm).
    fork_base_x = car_x0 + car_d - 20 + ext_x;
    color("Silver") {
        // Telescoping guide rails connecting carriage to coupler head.
        for (sy = [-1, 1]) {
            translate([car_x0 + 20, sy * 110 - 16, lift_z + carriage_height_mm / 2 - 18])
                cube([car_d - 20 + ext_x + 40, 32, 36]);
        }
    }
    // Blind-mate coupler fork head, twin tines, and alignment pin.
    color("SteelBlue")
        translate([fork_base_x, -170, lift_z + 30])
            cube([45, 340, carriage_height_mm - 60]);
    color("Goldenrod") {
        // Twin docking coupler tines.
        for (sy = [-1, 1]) {
            translate([fork_base_x + 45, sy * 110 - 24, lift_z + 45])
                cube([145, 48, 34]);
        }
        // Central blind-mate alignment nose pin and cassette lock dog.
        translate([fork_base_x + 45, 0, lift_z + carriage_height_mm / 2])
            rotate([0, 90, 0])
                cylinder(d = 36, h = 110);
    }
}

module acms_crawler_m2_concept() {
    track_undercarriage();
    crawler_chassis_and_bumper();
    battery_and_dock_bay();
    controls_and_sf0_pods();
    manipulator_mast_and_rack();
    elevating_carriage_and_coupler();
}

acms_crawler_m2_concept();

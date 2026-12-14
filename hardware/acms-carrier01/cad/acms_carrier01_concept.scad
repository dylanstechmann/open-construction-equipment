// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-CARRIER-01 CONCEPT ENVELOPE ONLY (14.0 x 2.5 x 1.1 m Autonomous 8 t Flatbed Carrier, DD04-MC-06).
// NOT fabrication CAD, NOT structurally validated, NOT a braking/steering release,
// and NOT a vehicle homologation drawing. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

wheel_r = wheel_diameter_mm / 2;
spine_top_z = spine_bottom_z_mm + spine_beam_h_mm;
deck_lift_z = deck_lift_frac * deck_lift_stroke_mm;
deck_bot_z = deck_stowed_z_mm + deck_lift_z;
deck_top_z = deck_bot_z + deck_thick_mm;

axle_x_list = (axle_count == 4)
    ? [-outer_axle_x_mm, -inner_axle_x_mm, inner_axle_x_mm, outer_axle_x_mm]
    : [for (i = [0 : axle_count - 1])
        -outer_axle_x_mm + ((axle_count > 1) ? i * (2 * outer_axle_x_mm / (axle_count - 1)) : 0)];

module twin_spine_chassis() {
    // Twin longitudinal A500 HSS main spine beams (280 x 180 mm) spanning [-6600, +6600] mm.
    color("SlateGray") {
        for (sy = [-1, 1]) {
            translate([-spine_length_mm / 2, sy * spine_half_spacing_mm - spine_beam_w_mm / 2, spine_bottom_z_mm])
                cube([spine_length_mm, spine_beam_w_mm, spine_beam_h_mm]);
        }
        // End header cross-beams embedded cleanly into twin spine inner webs.
        inner_gap = 2 * spine_half_spacing_mm - spine_beam_w_mm;
        for (sx = [-1, 1]) {
            translate([sx * (spine_length_mm / 2 - 90) - 88, -inner_gap / 2 - 4, spine_bottom_z_mm + 4])
                cube([176, inner_gap + 8, spine_beam_h_mm - 8]);
        }
        // Internal transverse ladder cross-ties at bogie planes, battery bays, and equipment bay (clear of inverters/HPU/manifold).
        for (tx = [-5400, -2700, -2000, -1300, 0, 1300, 2000, 2700, 5400]) {
            translate([tx - 70, -inner_gap / 2 - 4, spine_bottom_z_mm + 36])
                cube([140, inner_gap + 8, spine_beam_h_mm - 72]);
        }
        // Center-bay equipment subframe shelf tying inverters, HPU, and valve manifold to spines.
        translate([-1250, -inner_gap / 2 - 4, spine_bottom_z_mm + 8])
            cube([2500, inner_gap + 8, 28]);
    }
    // Stowed elastomer/steel deck rest pads seated atop twin spine beams (z = 706..820 mm).
    pad_top_overlap = (deck_lift_frac == 0) ? 4 : 0;
    color("DarkSlateGray") {
        for (rx = [-5400, -2000, 0, 2000, 5400]) {
            for (sy = [-1, 1]) {
                translate([rx - 140, sy * spine_half_spacing_mm - 78, spine_top_z - 4])
                    cube([280, 156, deck_stowed_z_mm - spine_top_z + 4 + pad_top_overlap]);
            }
        }
    }
}

module steerable_wheel_unit(steer_deg, side_sign) {
    // Steerable hub rotated around kingpin vertical axis (Z) at wheel centerline.
    rotate([0, 0, steer_deg]) {
        // Rubber tire grounded cleanly at z = 0 (wheel center at z = wheel_r).
        color("DimGray")
            rotate([90, 0, 0])
                cylinder(d = wheel_diameter_mm, h = wheel_width_mm, center = true);
        // Steel wheel rim protruding slightly beyond tire sidewalls.
        color("Silver")
            rotate([90, 0, 0])
                cylinder(d = wheel_diameter_mm * 0.56, h = wheel_width_mm + 16, center = true);
        // Planetary wheel hub cap & lug ring on outer face (stays inside +-1250 mm overall width).
        color("DarkSlateGray")
            translate([0, side_sign * (wheel_width_mm / 2 + 12), 0])
                rotate([90, 0, 0])
                    cylinder(d = wheel_diameter_mm * 0.28, h = 24, center = true);
        // Inboard spring-applied fail-safe brake drum housing and stub axle spindle.
        color("Crimson")
            translate([0, -side_sign * (wheel_width_mm / 2 + 48), 0])
                rotate([90, 0, 0])
                    cylinder(d = wheel_diameter_mm * 0.50, h = 104, center = true);
        color("SteelBlue")
            translate([0, -side_sign * 95, 0])
                rotate([90, 0, 0])
                    cylinder(d = 105, h = 190, center = true);
    }
    // Vertical kingpin steering knuckle column linking wheel spindle to axle beam.
    color("SteelBlue")
        translate([0, -side_sign * 145, 0])
            cylinder(d = 96, h = axle_beam_h_mm + 36, center = true);
}

module electric_bogie_axle(ax_x, steer_deg) {
    beam_span_y = 2 * (wheel_track_half_mm - 135);
    bolster_z0 = wheel_r + axle_beam_h_mm / 2;
    bolster_h = spine_bottom_z_mm - bolster_z0;

    translate([ax_x, 0, 0]) {
        // Transverse bogie axle beam and steering tie-rod linkage connected by end arms.
        color("SteelBlue") {
            translate([-axle_beam_w_mm / 2, -beam_span_y / 2, wheel_r - axle_beam_h_mm / 2])
                cube([axle_beam_w_mm, beam_span_y, axle_beam_h_mm]);
            // Steering linkage tie-rod aft of axle beam with end clevis arms.
            translate([axle_beam_w_mm / 2 + 32, -beam_span_y / 2 + 40, wheel_r - 22])
                cube([44, beam_span_y - 80, 44]);
            for (sy = [-1, 1]) {
                translate([axle_beam_w_mm / 2 - 8, sy * (beam_span_y / 2 - 70) - 24, wheel_r - 24])
                    cube([80, 48, 48]);
            }
        }
        // Bolted bogie bolster & pivot saddle connecting axle beam directly into twin spine beams.
        color("DarkSlateGray") {
            for (sy = [-1, 1]) {
                translate([-200, sy * spine_half_spacing_mm - 115, bolster_z0 - 6])
                    cube([400, 230, bolster_h + 12]);
            }
            // Center kingpin/turntable pivot ring embedded into cross-tie.
            translate([0, 0, bolster_z0 - 6])
                cylinder(d = 310, h = bolster_h + 46);
        }
        // 15 kW electric traction motor + planetary gearbox drive pod mounted centrally on axle beam.
        color("DarkOrange") {
            translate([-motor_pod_l_mm / 2, -motor_pod_d_mm / 2, wheel_r - motor_pod_d_mm / 2])
                cube([motor_pod_l_mm, motor_pod_d_mm, motor_pod_d_mm]);
            translate([0, 0, wheel_r])
                rotate([0, 90, 0])
                    cylinder(d = motor_pod_d_mm + 20, h = motor_pod_l_mm - 60, center = true);
        }
        // Left and right steerable wheel-hub assemblies grounded at z = 0.
        for (sy = [-1, 1]) {
            translate([0, sy * wheel_track_half_mm, wheel_r])
                steerable_wheel_unit(steer_deg, sy);
        }
    }
}

module bogie_undercarriage() {
    for (idx = [0 : len(axle_x_list) - 1]) {
        ax = axle_x_list[idx];
        // Front axles steer positively, rear axles counter-steer negatively; outer axles steer steeper.
        dir_sign = (ax < 0) ? 1 : -1;
        abs_x = (ax < 0) ? -ax : ax;
        mag_deg = (abs_x > (outer_axle_x_mm + inner_axle_x_mm) / 2)
            ? max_outer_steer_deg
            : max_inner_steer_deg;
        electric_bogie_axle(ax, dir_sign * mag_deg * wheel_steer_frac);
    }
}

module under_slung_energy_and_inverters() {
    bat_z0 = spine_top_z - battery_box_h_mm - 4;
    // Dual under-slung 96 V / 30 kWh LFP battery enclosures (60 kWh combined) between twin spines.
    for (sx = [-1, 1]) {
        bx = sx * battery_x_offset_mm;
        color("ForestGreen")
            translate([bx - battery_box_l_mm / 2, -battery_box_w_mm / 2, bat_z0])
                cube([battery_box_l_mm, battery_box_w_mm, battery_box_h_mm]);
        // Steel battery cradle hanger straps tying enclosure into twin spine webs.
        color("DarkSlateGray") {
            for (hx = [-battery_box_l_mm * 0.34, battery_box_l_mm * 0.34]) {
                translate([bx + hx - 40, -spine_half_spacing_mm + spine_beam_w_mm / 2 - 6, bat_z0 - 18])
                    cube([80, 2 * spine_half_spacing_mm - spine_beam_w_mm + 12, 24]);
                for (sy = [-1, 1]) {
                    y_strap = (sy > 0) ? (battery_box_w_mm / 2 - 4) : (-spine_half_spacing_mm + spine_beam_w_mm / 2 - 6);
                    w_strap = spine_half_spacing_mm - spine_beam_w_mm / 2 - battery_box_w_mm / 2 + 10;
                    translate([bx + hx - 40, y_strap, bat_z0 - 18])
                        cube([80, w_strap, battery_box_h_mm + 10]);
                }
            }
        }
        // HV orange BMS junction cover and manual disconnect accent on enclosure face.
        color("OrangeRed")
            translate([bx - 160, -battery_box_w_mm / 2 - 18, bat_z0 + 105])
                cube([320, 24, 130]);
    }

    // Dual 96 V traction inverter enclosures seated on center-bay equipment subframe (-Y side).
    inv_z0 = spine_bottom_z_mm + 30;
    for (ix = [-750, 750]) {
        color("DarkGoldenrod")
            translate([ix - inverter_l_mm / 2, -230 - inverter_w_mm / 2, inv_z0])
                cube([inverter_l_mm, inverter_w_mm, inverter_h_mm - 30]);
        // HV contactor distribution header on inverter face.
        color("OrangeRed")
            translate([ix - inverter_l_mm / 2 + 40, -230 - inverter_w_mm / 2 - 16, inv_z0 + 60])
                cube([240, 22, 115]);
    }
}

module hydraulic_leveling_system() {
    // 10 kW electro-hydraulic leveling power pack seated on center-bay equipment subframe (+Y side, clear of tx=0 cross-tie).
    hpu_z0 = spine_bottom_z_mm + 30;
    color("Teal")
        translate([-620 - hpu_l_mm / 2, 230 - hpu_w_mm / 2, hpu_z0])
            cube([hpu_l_mm, hpu_w_mm, hpu_h_mm - 50]);
    // 10 kW electric pump motor housing coupled to HPU reservoir.
    color("DarkSlateGray")
        translate([-620 - hpu_l_mm / 2 + 210, 230, hpu_z0 + 135])
            rotate([0, 90, 0])
                cylinder(d = 210, h = 340, center = true);

    // Pilot-operated counterbalance load-holding leveling valve manifold (+Y center bay).
    man_z0 = spine_bottom_z_mm + 30;
    color("Goldenrod")
        translate([560 - manifold_l_mm / 2, 230 - manifold_w_mm / 2, man_z0])
            cube([manifold_l_mm, manifold_w_mm, manifold_h_mm - 20]);
    // Shielded hydraulic distribution trunk linking center manifold to corner cylinder bays.
    color("DimGray")
        translate([-cyl_x_offset_mm, 230 - 42, spine_bottom_z_mm + 44])
            cube([2 * cyl_x_offset_mm, 84, 56]);

    // 4-corner hydraulic deck-leveling cylinders mounted on spine outrigger brackets.
    cyl_base_z = spine_bottom_z_mm + 24;
    rod_ext_h = deck_bot_z - (cyl_base_z + cyl_barrel_h_mm) + 14;
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            cx = sx * cyl_x_offset_mm;
            cy = sy * cyl_y_offset_mm;
            // Reinforced outrigger saddle bracket embedded cleanly into outer spine web.
            color("SlateGray") {
                y_inner = (sy > 0) ? (spine_half_spacing_mm + spine_beam_w_mm / 2 - 8) : (cy - 92);
                y_span = (sy > 0) ? (cy + 92 - y_inner) : (-(spine_half_spacing_mm + spine_beam_w_mm / 2 - 8) - y_inner);
                translate([cx - 108, y_inner, cyl_base_z - 18])
                    cube([216, y_span, 108]);
            }
            // Yellow hydraulic cylinder barrel seated in outrigger saddle.
            color("Gold")
                translate([cx, cy, cyl_base_z])
                    cylinder(d = cyl_barrel_d_mm, h = cyl_barrel_h_mm);
            // Extending chrome piston rod staying solidly coupled into barrel and lifting deck underside.
            color("Silver")
                translate([cx, cy, cyl_base_z + cyl_barrel_h_mm - 10])
                    cylinder(d = cyl_rod_d_mm, h = rod_ext_h);
            // Upper deck clevis bearing pad welded to deck underside.
            color("DarkSlateGray")
                translate([cx - 78, cy - 78, deck_bot_z - 26])
                    cube([156, 156, 30]);
        }
    }
}

module lifting_flatbed_deck() {
    // 4-segment spliced A36 steel flatbed deck (13680 x 2500 x 160 mm).
    color("LightSteelBlue") {
        translate([-deck_length_mm / 2, -overall_width_mm / 2, deck_bot_z])
            cube([deck_length_mm, overall_width_mm, deck_thick_mm]);
    }
    // Modular segment splice ribs (3 bolted transverse splice seams dividing 4 deck modules, inside 2500 mm width).
    color("SteelBlue") {
        for (sx = [-3420, 0, 3420]) {
            translate([sx - 85, -overall_width_mm / 2 + 4, deck_bot_z - 12])
                cube([170, overall_width_mm - 8, deck_thick_mm + 16]);
        }
        // Underside vertical guide skirts embracing twin spine beams during 100 mm lift stroke.
        for (gx = [-1000, 1000]) {
            for (sy = [-1, 1]) {
                translate([gx - 320, sy * (spine_half_spacing_mm + spine_beam_w_mm / 2 + 45) - 45, deck_bot_z - 108])
                    cube([640, 90, 112]);
            }
        }
        // Continuous perimeter side rub rails flush with +-Y deck edges (z = deck_top_z..+70 mm).
        for (sy = [-1, 1]) {
            y0 = (sy > 0) ? (overall_width_mm / 2 - rub_rail_w_mm) : (-overall_width_mm / 2);
            translate([-deck_length_mm / 2 + 4, y0 + 2, deck_top_z - 4])
                cube([deck_length_mm - 8, rub_rail_w_mm - 4, rub_rail_h_mm + 4]);
        }
    }
    // 4 corner positive mechanical AR400/4140 cassette twist-lock drop-latch blocks.
    // Top of twist-lock cones hits z = 820 + 160 + 120 = 1100 mm (overall_height_mm) when stowed.
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            lx = sx * twistlock_x_mm;
            ly = sy * twistlock_y_mm;
            // Twist-lock latch body housing embedded 4 mm into deck top plate.
            color("Crimson")
                translate([lx - twistlock_l_mm / 2, ly - twistlock_w_mm / 2, deck_top_z - 4])
                    cube([twistlock_l_mm, twistlock_w_mm, twistlock_h_mm - 41]);
            // Beveled ISO-style twist-lock engagement cone atop housing (exact top at deck_top_z + twistlock_h_mm).
            color("FireBrick")
                translate([lx, ly, deck_top_z + twistlock_h_mm - 49])
                    cylinder(d1 = 130, d2 = 74, h = 49);
            // Positive lock-state proximity switch box embedded cleanly on inboard latch face.
            color("Gold")
                translate([lx - 55, ly - sy * (twistlock_w_mm / 2 + 22) - 26, deck_top_z + 10])
                    cube([110, 52, 55]);
        }
    }
}

module controls_sensors_and_safety_bumpers() {
    // Front overhang: autonomous drive-by-wire PLC cabinet (-X) tied to spine webs.
    inner_gap = 2 * spine_half_spacing_mm - spine_beam_w_mm;
    color("RoyalBlue")
        translate([-6150 - cabinet_l_mm / 2, -cabinet_w_mm / 2, spine_bottom_z_mm + 8])
            cube([cabinet_l_mm, cabinet_w_mm, cabinet_h_mm - 16]);
    color("DarkSlateGray")
        translate([-6150 - 60, -inner_gap / 2 - 6, spine_bottom_z_mm + 40])
            cube([120, inner_gap + 12, 60]);

    // Rear overhang: independent hardwired safety relay & crane-slew interlock cabinet (+X).
    color("Crimson")
        translate([6150 - cabinet_l_mm / 2, -cabinet_w_mm / 2, spine_bottom_z_mm + 8])
            cube([cabinet_l_mm, cabinet_w_mm, cabinet_h_mm - 16]);
    color("DarkSlateGray")
        translate([6150 - 60, -inner_gap / 2 - 6, spine_bottom_z_mm + 40])
            cube([120, inner_gap + 12, 60]);

    // Front and rear +/-15 mm docking proximity sensor bars and hardwired E-stop bumpers.
    for (sx = [-1, 1]) {
        // Docking proximity sensor bar tied into spine end header.
        bar_x = sx * (spine_length_mm / 2 + sensor_bar_l_mm / 2 - 6);
        color("DodgerBlue")
            translate([bar_x - sensor_bar_l_mm / 2, -sensor_bar_w_mm / 2, spine_bottom_z_mm + 85])
                cube([sensor_bar_l_mm, sensor_bar_w_mm, sensor_bar_h_mm]);
        color("Cyan") {
            for (sy = [-460, 460]) {
                translate([bar_x + sx * (sensor_bar_l_mm / 2 - 4), sy, spine_bottom_z_mm + 150])
                    rotate([0, 90, 0])
                        cylinder(d = 64, h = 44, center = true);
            }
        }
        // Full-width compressible hardwired E-stop bumper reaching +-overall_length_mm/2 (+-7000 mm).
        bump_x_center = sx * (overall_length_mm / 2 - bumper_l_mm / 2);
        color("Gold")
            translate([bump_x_center - bumper_l_mm / 2, -bumper_w_mm / 2, spine_bottom_z_mm + 40])
                cube([bumper_l_mm, bumper_w_mm, bumper_h_mm]);
        // High-visibility safety contact strip recessed flush at bumper outer face (+-7000 mm).
        color("Crimson")
            translate([bump_x_center + sx * (bumper_l_mm / 2 - 14) - 14, -bumper_w_mm / 2 + 40, spine_bottom_z_mm + 88])
                cube([28, bumper_w_mm - 80, 84]);
        // Bumper support struts embedded cleanly into spine end header and bumper inner face.
        color("DarkSlateGray") {
            strut_len = overall_length_mm / 2 - bumper_l_mm - spine_length_mm / 2 + 16;
            strut_x0 = (sx > 0) ? (spine_length_mm / 2 - 8) : (-overall_length_mm / 2 + bumper_l_mm - 8);
            for (sy = [-1, 1]) {
                translate([strut_x0, sy * spine_half_spacing_mm - 45, spine_bottom_z_mm + 75])
                    cube([strut_len, 90, 110]);
            }
        }
        // Corner manual mushroom E-stop buttons recessed cleanly on deck end corners (inside 14000x2500 mm).
        for (sy = [-1, 1]) {
            ex = sx * (deck_length_mm / 2 - 4);
            ey = sy * (overall_width_mm / 2 - 110);
            color("Gold")
                translate([ex + (sx > 0 ? 0 : -40), ey - 45, deck_bot_z + 35])
                    cube([40, 90, 90]);
            color("Red")
                translate([ex + sx * 44, ey, deck_bot_z + 80])
                    rotate([0, 90, 0])
                        cylinder(d = 56, h = 28, center = true);
        }
    }
}

module acms_carrier01_concept() {
    twin_spine_chassis();
    bogie_undercarriage();
    under_slung_energy_and_inverters();
    hydraulic_leveling_system();
    lifting_flatbed_deck();
    controls_sensors_and_safety_bumpers();
}

acms_carrier01_concept();

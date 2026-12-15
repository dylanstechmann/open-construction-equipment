// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-SERVE (V2R) CONCEPT ENVELOPE ONLY (0.85 x 0.60 x 1.40 m Holonomic Service Robot).
// NOT fabrication CAD, NOT structurally validated, NOT a stability proof,
// and NOT an autonomous hardware release. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

axle_z = wheel_diameter_mm / 2;
chassis_bot_z = 135;
deck_bot_z = scissor_deck_base_z_mm + lift_frac * scissor_max_lift_mm;
deck_top_z = deck_bot_z + scissor_deck_thick_mm;
out_dx = outrigger_frac * outrigger_extend_mm;

module swerve_wheel_pods() {
    // Four independent 48 V steer-drive (swerve) wheel pods touching exact z = 0.000 mm.
    for (sx = [-1, 1]) {
        for (sy = [-1, 1]) {
            wx = sx * wheel_x_half_mm;
            wy = sy * wheel_y_half_mm;
            // Non-marking polyurethane tire touching z = 0..wheel_diameter_mm.
            color("DimGray")
                translate([wx, wy, axle_z])
                    rotate([90, 0, 0])
                        cylinder(d = wheel_diameter_mm, h = wheel_width_mm, center = true);
            // Alloy wheel hub and spring-applied electromagnetic holding brake drum.
            color("Silver")
                translate([wx, wy, axle_z])
                    rotate([90, 0, 0])
                        cylinder(d = wheel_diameter_mm * 0.54, h = wheel_width_mm + 24, center = true);
            // Swerve fork cheeks straddling wheel up to cylindrical steering turret inside chassis.
            color("SteelBlue") {
                for (fy = [-1, 1]) {
                    translate([wx - 22, wy + fy * (wheel_width_mm / 2 + 12) - 9, axle_z - 14])
                        cube([44, 18, (chassis_bot_z + 10) - (axle_z - 14)]);
                }
                // Upper fork crown and steering turret bearing housing overlapping chassis underside cleanly.
                translate([wx, wy, chassis_bot_z - 18])
                    cylinder(d = 98, h = 42);
            }
        }
    }
}

module chassis_bumper_and_battery() {
    // Low-CG 220 kg holonomic steel/aluminum core chassis tub.
    color("SlateGray")
        translate([-core_length_mm / 2, -core_width_mm / 2, chassis_bot_z])
            cube([core_length_mm, core_width_mm, chassis_height_mm - chassis_bot_z]);

    // Recessed forward/rear corridor pinch proximity sensor bars behind bumper faces.
    color("ForestGreen") {
        for (sx = [-1, 1]) {
            translate([sx * (core_length_mm / 2 - 4) - 10, -145, chassis_bot_z + 32])
                cube([20, 290, 48]);
        }
    }

    // Wrap-around SF0 <=5 N pressure-sensitive tactile bumper ring (exact outer plan = 850 x 600 mm).
    bump_z0 = chassis_bot_z + 10;
    bump_h = chassis_height_mm - chassis_bot_z - 22;
    color("OrangeRed") {
        // Front and rear bumper rails overlapping chassis tub by 4 mm for clean CGAL union.
        translate([core_length_mm / 2 - 4, -core_width_mm / 2, bump_z0])
            cube([bumper_thick_mm + 4, core_width_mm, bump_h]);
        translate([-overall_length_mm / 2, -core_width_mm / 2, bump_z0])
            cube([bumper_thick_mm + 4, core_width_mm, bump_h]);
        // Left and right side bumper rails.
        translate([-core_length_mm / 2, core_width_mm / 2 - 4, bump_z0])
            cube([core_length_mm, bumper_thick_mm + 4, bump_h]);
        translate([-core_length_mm / 2, -overall_width_mm / 2, bump_z0])
            cube([core_length_mm, bumper_thick_mm + 4, bump_h]);
        // Four corner bumper caps closing the 850 x 600 mm perimeter cleanly.
        for (sx = [-1, 1]) {
            for (sy = [-1, 1]) {
                cx = (sx > 0) ? (core_length_mm / 2 - 4) : (-overall_length_mm / 2);
                cy = (sy > 0) ? (core_width_mm / 2 - 4) : (-overall_width_mm / 2);
                translate([cx, cy, bump_z0])
                    cube([bumper_thick_mm + 4, bumper_thick_mm + 4, bump_h]);
            }
        }
    }

    // Rear T10 mechanical recovery tow clevis tucked cleanly inside x >= -423 mm.
    color("DarkSlateGray")
        translate([-overall_length_mm / 2 + 4, -48, chassis_bot_z + 24])
            cube([34, 96, 68]);

    // Unified 1S 48 V / 5 kWh / 30 kg LFP battery brick in low central-rear bay (clear of scissor tracks).
    bat_x0 = -345;
    color("DarkSlateGray")
        translate([bat_x0, -battery_bay_w_mm / 2, chassis_height_mm - 4])
            cube([battery_bay_l_mm, battery_bay_w_mm, battery_bay_h_mm - 16]);
    color("SeaGreen")
        translate([bat_x0 + 8, -battery_bay_w_mm / 2 + 8, chassis_height_mm + battery_bay_h_mm - 22])
            cube([battery_bay_l_mm - 16, battery_bay_w_mm - 16, 22]);

    // Rear 10 kW DC fast-dock gold contact bars behind battery bay.
    color("Goldenrod") {
        for (sy = [-1, 1]) {
            translate([bat_x0 - 34, sy * 72 - 22, chassis_height_mm + 28])
                cube([38, 44, 78]);
        }
    }

    // Side-mounted lockable rotary LOTO disconnect switch recessed inside +Y bumper depth.
    color("Gold")
        translate([-190, core_width_mm / 2 - 22, chassis_bot_z + 22])
            cube([74, 34, 74]);
    color("Crimson")
        translate([-153, core_width_mm / 2 + 8, chassis_bot_z + 59])
            rotate([-90, 0, 0])
                cylinder(d = 38, h = 14);
}

module deployable_front_outriggers() {
    // Twin telescoping front steel outriggers extending 450 mm ahead of front axle to capture 250 kg CG.
    beam_z0 = chassis_bot_z + 24;
    pad_thick = 22;
    pad_bot_z = (1.0 - outrigger_frac) * 98;
    nose_x = 342 + out_dx;

    for (sy = [-1, 1]) {
        oy = sy * outrigger_y_offset_mm;
        // Fixed chassis guide sleeve housing outrigger beam.
        color("DarkSlateGray")
            translate([-40, oy - (outrigger_beam_w_mm + 16) / 2, beam_z0 - 8])
                cube([410, outrigger_beam_w_mm + 16, outrigger_beam_w_mm + 16]);
        // Telescoping steel outrigger arm sliding forward with outrigger_frac.
        color("Goldenrod")
            translate([-20 + out_dx, oy - outrigger_beam_w_mm / 2, beam_z0])
                cube([370, outrigger_beam_w_mm, outrigger_beam_w_mm]);
        // Vertical electric stabilizer jack barrel at outrigger nose (retracted nose_x + 54 = 396 <= 425).
        color("SteelBlue")
            translate([nose_x, oy - 34, beam_z0 - 12])
                cube([54, 68, 108]);
        // Telescoping drop-down jack rod + rubber ground stabilizer pad planting at z = 0 when outrigger_frac = 1.0.
        rod_bot_z = pad_bot_z + pad_thick - 4;
        rod_top_z = beam_z0 + 48;
        color("Silver")
            translate([nose_x + 27, oy, rod_bot_z])
                cylinder(d = 32, h = rod_top_z - rod_bot_z);
        color("DimGray")
            translate([nose_x + 27 - outrigger_pad_size_mm / 2, oy - outrigger_pad_size_mm / 2, pad_bot_z])
                cube([outrigger_pad_size_mm, outrigger_pad_size_mm, pad_thick]);
    }
}

module scissor_arm_link(x1, z1, x2, z2, yc, thick_y, bar_w) {
    dx = x2 - x1;
    dz = z2 - z1;
    len = sqrt(dx * dx + dz * dz);
    ang = atan2(dz, dx);
    translate([x1, yc - thick_y / 2, z1])
        rotate([0, -ang, 0])
            translate([-18, 0, -bar_w / 2])
                cube([len + 36, thick_y, bar_w]);
}

module three_stage_scissor_lift() {
    // Lower slide channels bolted atop chassis deck and upper slide channels beneath service deck.
    z_base = chassis_height_mm + 24;
    z_top = deck_bot_z + 10;
    h_stage = (z_top - z_base) / 3;
    dx_span = sqrt(scissor_arm_len_mm * scissor_arm_len_mm - h_stage * h_stage);
    x_left = -dx_span / 2;
    x_right = dx_span / 2;

    for (sy = [-1, 1]) {
        y_outer = sy * 232;
        y_inner = sy * 204;
        y_mid = sy * 218;
        // Base and upper UHMWPE/steel guide channels.
        color("DarkSlateGray") {
            translate([-330, y_mid - 26, chassis_height_mm - 4])
                cube([660, 52, 34]);
            translate([-330, y_mid - 26, deck_bot_z - 16])
                cube([660, 52, 26]);
        }
        // Three stacked X-linkage stages with laterally offset inner/outer arms + pivot pins.
        for (st = [0 : 2]) {
            za = z_base + st * h_stage;
            zb = za + h_stage;
            zm = (za + zb) / 2;
            color("SteelBlue")
                scissor_arm_link(x_left, za, x_right, zb, y_outer, 20, 32);
            color("LightSteelBlue")
                scissor_arm_link(x_right, za, x_left, zb, y_inner, 20, 32);
            // Center scissor pivot pin + end stage trunnion pins joining both arms cleanly.
            color("Silver") {
                translate([0, y_mid, zm])
                    rotate([90, 0, 0])
                        cylinder(d = 24, h = 56, center = true);
                translate([x_left, y_mid, za])
                    rotate([90, 0, 0])
                        cylinder(d = 24, h = 56, center = true);
                translate([x_right, y_mid, za])
                    rotate([90, 0, 0])
                        cylinder(d = 24, h = 56, center = true);
            }
        }
        // Top stage trunnion pins into upper deck rails.
        color("Silver") {
            translate([x_left, y_mid, z_top])
                rotate([90, 0, 0])
                    cylinder(d = 24, h = 56, center = true);
            translate([x_right, y_mid, z_top])
                rotate([90, 0, 0])
                    cylinder(d = 24, h = 56, center = true);
        }
    }

    // Transverse stage cross-bars stabilizing left and right scissor stacks.
    color("SlateGray") {
        for (st = [1 : 2]) {
            zc = z_base + st * h_stage;
            translate([x_left, 0, zc])
                rotate([90, 0, 0])
                    cylinder(d = 28, h = 440, center = true);
            translate([x_right, 0, zc])
                rotate([90, 0, 0])
                    cylinder(d = 28, h = 440, center = true);
        }
    }

    // Central electric linear lift actuator barrel + extending chrome rod + crimson anti-drop ratchet pawl.
    act_x1 = -130;
    act_z1 = z_base;
    act_x2 = 110;
    act_z2 = z_base + h_stage * 1.5;
    adx = act_x2 - act_x1;
    adz = act_z2 - act_z1;
    alen = sqrt(adx * adx + adz * adz);
    aang = atan2(adz, adx);
    translate([act_x1, 0, act_z1])
        rotate([0, -aang, 0]) {
            color("DarkOrange")
                rotate([0, 90, 0])
                    cylinder(d = 66, h = 210);
            color("Silver")
                rotate([0, 90, 0])
                    cylinder(d = 34, h = alen);
        }
    color("Crimson")
        translate([x_left - 24, -185, z_base + h_stage - 28])
            cube([56, 36, 56]);
}

module elevated_deck_wrist_and_magazine() {
    // Upper structural service deck plate riding atop scissor lift.
    color("SlateGray")
        translate([-385, -265, deck_bot_z])
            cube([770, 530, scissor_deck_thick_mm]);

    // --- FORWARD: 6-DOF COMPLIANT BLIND-MATE WRIST (ACMS-V2-MANIFOLD-6S, <=120 N) ---
    wrist_center_z = deck_top_z + 250;
    // Sturdy wrist mounting pedestal with rotary yaw base ring.
    color("DarkSlateGray")
        translate([35, -135, deck_top_z - 4])
            cube([160, 270, 345]);
    color("SlateGray")
        translate([190, 0, wrist_center_z])
            rotate([0, 90, 0])
                cylinder(d = 240, h = 32);

    // Six angled Stewart/RCC compliant flexure struts linking pedestal to 6-axis F-T collar.
    color("Silver") {
        for (k = [0 : 5]) {
            a1 = k * 60;
            a2 = a1 + 25;
            p1 = [212, 92 * cos(a1), wrist_center_z + 92 * sin(a1)];
            p2 = [292, 82 * cos(a2), wrist_center_z + 82 * sin(a2)];
            sdx = p2[0] - p1[0];
            sdy = p2[1] - p1[1];
            sdz = p2[2] - p1[2];
            slen = sqrt(sdx * sdx + sdy * sdy + sdz * sdz);
            translate(p1)
                rotate([0, acos(sdz / slen), atan2(sdy, sdx)])
                    cylinder(d = 18, h = slen);
        }
    }

    // 6-axis F-T compliance sensor collar (Gold).
    color("Gold")
        translate([285, 0, wrist_center_z])
            rotate([0, 90, 0])
                cylinder(d = 210, h = 42);

    // Forward ACMS-V2-MANIFOLD-6S blind-mate docking plate (exact wrist_width_mm = 320 mm).
    plate_x0 = 322;
    color("SteelBlue")
        translate([plate_x0, -wrist_width_mm / 2, wrist_center_z - wrist_height_mm / 2])
            cube([34, wrist_width_mm, wrist_height_mm]);

    // Tapered +/-10 mm capture guide cones + 6 fluid/power/data coupler bosses + <=120 N cam lever (x <= 406 <= 425).
    color("Goldenrod") {
        for (cy = [-1, 1]) {
            translate([plate_x0 + 30, cy * 112, wrist_center_z + 95])
                rotate([0, 90, 0])
                    cylinder(d1 = 44, d2 = 16, h = 54);
        }
    }
    color("Silver") {
        for (row = [-1, 0, 1]) {
            for (col = [-1, 1]) {
                translate([plate_x0 + 30, col * 58, wrist_center_z - 25 + row * 68])
                    rotate([0, 90, 0])
                        cylinder(d = 34, h = 36);
            }
        }
    }
    color("DarkOrange")
        translate([plate_x0 + 26, -16, wrist_center_z - wrist_height_mm / 2 + 12])
            cube([44, 32, 92]);

    // Twin AprilTag fine-docking stereo cameras atop wrist plate.
    color("ForestGreen") {
        for (cy = [-1, 1]) {
            translate([plate_x0 - 20, cy * 88 - 26, wrist_center_z + wrist_height_mm / 2 - 4])
                cube([62, 52, 46]);
        }
    }

    // --- REAR: ONBOARD SERVICE TOOL MAGAZINE (DN 32-150 MICRO-JETTER + DIAGNOSTICS) ---
    // DN 32-150 micro-jetter high-pressure hose reel drum & cradle (-Y side).
    reel_x = -215;
    reel_y = -135;
    reel_z = deck_top_z + 145;
    color("DarkSlateGray")
        translate([reel_x - 115, reel_y - 95, deck_top_z - 4])
            cube([230, 190, 62]);
    color("Teal")
        translate([reel_x, reel_y, reel_z])
            rotate([90, 0, 0])
                cylinder(d = 225, h = 150, center = true);
    color("DarkOrange")
        translate([reel_x, reel_y, reel_z])
            rotate([90, 0, 0])
                cylinder(d = 200, h = 104, center = true);
    // Articulating borescope & micro-jetter nozzle stowage pod.
    color("Silver")
        translate([reel_x - 140, reel_y - 32, deck_top_z + 110])
            cube([60, 64, 140]);

    // Modular diagnostic tool rack (+Y side: SSCB self-test probe, thermal/mmWave pod, M12 driver).
    color("DimGray")
        translate([-355, 20, deck_top_z - 4])
            cube([320, 215, 255]);
    color("Gold")
        translate([-335, 45, deck_top_z + 245])
            cylinder(d = 46, h = 42);
    color("ForestGreen")
        translate([-245, 45, deck_top_z + 245])
            cylinder(d = 46, h = 42);
    color("DodgerBlue")
        translate([-155, 45, deck_top_z + 245])
            cylinder(d = 46, h = 42);

    // --- UPPER CONTROLS & INDEPENDENT SF0 SAFETY POD + TOP LIDAR ARCH (exact z = 1400 mm @ lift=0) ---
    pod_z0 = deck_top_z + 290;
    // Platform shelf supporting SF1 PLC & SF0 safety pods above rear tool magazine.
    color("SlateGray")
        translate([-365, -245, pod_z0 - 20])
            cube([340, 490, 26]);
    for (py = [-1, 1]) {
        color("SlateGray")
            translate([-365, py * 228 - 17, deck_top_z - 4])
                cube([42, 34, 294]);
        color("SlateGray")
            translate([-67, py * 228 - 17, deck_top_z - 4])
                cube([42, 34, 294]);
    }
    // Non-safety-rated SF1 autonomy & SLAM PLC cabinet (+Y).
    color("RoyalBlue")
        translate([-345, 20, pod_z0])
            cube([295, 200, 195]);
    // Independent hardwired SF0 safety relay cabinet (-Y) with dual mushroom E-stops.
    color("Crimson")
        translate([-345, -220, pod_z0])
            cube([295, 200, 195]);
    for (dx = [75, 220]) {
        color("Gold")
            translate([-345 + dx, -120, pod_z0 + 190])
                cylinder(d = 58, h = 22);
        color("Red")
            translate([-345 + dx, -120, pod_z0 + 208])
                cylinder(d = 48, h = 26);
    }

    // 360-deg safety/SLAM 2D LiDAR sensor turret tucked under protective roll-hoop arch.
    lidar_x = -195;
    color("DarkSlateGray")
        translate([lidar_x, 0, pod_z0 + 190])
            cylinder(d = 128, h = 45);
    color("ForestGreen")
        translate([lidar_x, 0, pod_z0 + 230])
            cylinder(d = 110, h = 92);

    // Protective LiDAR roll-hoop arch whose flat top crown reaches exact z = deck_top_z + 700 = 1400.0 mm @ lift=0.
    arch_top_z = deck_top_z + (overall_height_mm - scissor_deck_base_z_mm - scissor_deck_thick_mm);
    color("SteelBlue") {
        for (ay = [-1, 1]) {
            translate([lidar_x - 24, ay * 226 - 18, pod_z0 - 10])
                cube([48, 36, arch_top_z - (pod_z0 - 10) - 24]);
        }
        translate([lidar_x - 28, -244, arch_top_z - 32])
            cube([56, 488, 32]);
    }
}

module acms_v2_m_serve_concept() {
    swerve_wheel_pods();
    chassis_bumper_and_battery();
    deployable_front_outriggers();
    three_stage_scissor_lift();
    elevated_deck_wrist_and_magazine();
}

acms_v2_m_serve_concept();

// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-M-EARTH CONCEPT ENVELOPE ONLY (3.4 x 1.8 x 2.2 m Autonomous Site-Prep, Helical-Pile & Soil-Assay Crawler).
// NOT fabrication CAD, NOT structurally validated, NOT a ROPS/FOPS design,
// NOT a braking certification, and NOT a construction drawing. Visualization envelope only.

include <parameters.scad>

$fn = visual_detail;

boom_lift_deg = boom_lift_frac * 32.0;
auger_tilt_deg = auger_tilt_frac * 26.0;

// Exact rotated coordinates of boom elbow and front tip around (boom_pivot_x_mm, boom_pivot_z_mm).
// OpenSCAD rotate([0, -a, 0]) maps local (dx, dz) -> (dx*cos(a) - dz*sin(a), dx*sin(a) + dz*cos(a)).
elbow_local_x = 1050;
elbow_local_z = 110;
elbow_world_x = boom_pivot_x_mm + elbow_local_x * cos(boom_lift_deg) - elbow_local_z * sin(boom_lift_deg);
elbow_world_z = boom_pivot_z_mm + elbow_local_x * sin(boom_lift_deg) + elbow_local_z * cos(boom_lift_deg);

tip_world_x = boom_pivot_x_mm + boom_tip_dx_mm * cos(boom_lift_deg) - boom_tip_dz_mm * sin(boom_lift_deg);
tip_world_z = boom_pivot_z_mm + boom_tip_dx_mm * sin(boom_lift_deg) + boom_tip_dz_mm * cos(boom_lift_deg);

module beam_between(p1, p2, w_y, h_z) {
    dx = p2[0] - p1[0];
    dy = p2[1] - p1[1];
    dz = p2[2] - p1[2];
    horiz = sqrt(dx * dx + dy * dy);
    len = sqrt(horiz * horiz + dz * dz);
    translate(p1)
        rotate([0, -atan2(dz, horiz), atan2(dy, dx)])
            translate([-8, -w_y / 2, -h_z / 2])
                cube([len + 16, w_y, h_z]);
}

module cyl_between(p1, p2, dia) {
    dx = p2[0] - p1[0];
    dy = p2[1] - p1[1];
    dz = p2[2] - p1[2];
    horiz = sqrt(dx * dx + dy * dy);
    len = sqrt(horiz * horiz + dz * dz);
    translate(p1)
        rotate([0, 90 - atan2(dz, horiz), atan2(dy, dx)])
            cylinder(d = dia, h = len);
}

module track_pod(side) {
    cy = side * track_center_y_mm;
    drum_r = track_height_mm / 2 - 22;
    drum_dx = track_length_mm / 2 - track_height_mm / 2;
    x_rear = track_center_x_mm - drum_dx;
    x_front = track_center_x_mm + drum_dx;

    // Continuous elastomer/steel track loop core (cleanly recessed 22 mm for outer grouser plates).
    color("DimGray") {
        hull() {
            translate([x_rear, cy, track_height_mm / 2])
                rotate([90, 0, 0])
                    cylinder(r = drum_r, h = track_width_mm - 24, center = true);
            translate([x_front, cy, track_height_mm / 2])
                rotate([90, 0, 0])
                    cylinder(r = drum_r, h = track_width_mm - 24, center = true);
        }
    }
    // Flat bottom/top grouser tread cleats defining exact z=0, z=track_height_mm, and y=+/-900 mm envelope.
    color("DarkSlateGray") {
        for (i = [0 : 10]) {
            gx = x_rear + i * ((x_front - x_rear) / 10);
            translate([gx - 34, cy - track_width_mm / 2, 0])
                cube([68, track_width_mm, 34]);
            translate([gx - 34, cy - track_width_mm / 2, track_height_mm - 34])
                cube([68, track_width_mm, 34]);
        }
        // Heavy steel side track frame carrier beam + 5 bogie rollers + 2 top carrier rollers.
        translate([x_rear - 40, cy - track_width_mm / 2 + 12, 180])
            cube([(x_front - x_rear) + 80, track_width_mm - 24, 240]);
    }
    color("SlateGray") {
        for (i = [0 : 4]) {
            rx = x_rear + 170 + i * ((x_front - x_rear - 340) / 4);
            translate([rx, cy, 125])
                rotate([90, 0, 0])
                    cylinder(d = 175, h = track_width_mm - 14, center = true);
        }
        // Front idler wheel & rear drive sprocket hub.
        translate([x_front, cy, track_height_mm / 2])
            rotate([90, 0, 0])
                cylinder(d = 380, h = track_width_mm - 12, center = true);
        translate([x_rear, cy, track_height_mm / 2])
            rotate([90, 0, 0])
                cylinder(d = 410, h = track_width_mm - 12, center = true);
    }
    // Inboard 15 kW electric traction gearmotor + 3-circuit spring-applied brake drum/caliper stack.
    inboard_y = cy - side * (track_width_mm / 2 + 105);
    color("DarkOrange")
        translate([x_rear, inboard_y, track_height_mm / 2 + 30])
            rotate([90, 0, 0])
                cylinder(d = 260, h = 230, center = true);
    color("Crimson")
        translate([x_rear, cy - side * (track_width_mm / 2 + 25), track_height_mm / 2 + 30])
            rotate([90, 0, 0])
                cylinder(d = 320, h = 76, center = true);
}

module chassis_and_energy_bay() {
    // Twin welded transverse undercarriage mounting axle beams connecting left/right track pods.
    color("DarkSlateGray") {
        for (ax = [track_center_x_mm - 560, track_center_x_mm + 460]) {
            translate([ax - 110, -track_center_y_mm, 245])
                cube([220, 2 * track_center_y_mm, 175]);
        }
    }
    // Main welded steel lower chassis tub.
    tub_x0 = -1420;
    color("SlateGray")
        translate([tub_x0, -chassis_width_mm / 2, chassis_bottom_z_mm])
            cube([chassis_length_mm, chassis_width_mm, chassis_height_mm]);
    // Tertiary independent spring-applied emergency/parking brake arrestor module on rear cross-shaft.
    color("Crimson")
        translate([track_center_x_mm - 670, -140, 355])
            cube([240, 280, 210]);
    // Rear twin boom-pivot structural towers rising cleanly from chassis tub.
    color("SteelBlue") {
        for (sy = [-1, 1]) {
            ty = sy * (chassis_width_mm / 2 - 10);
            translate([boom_pivot_x_mm - 180, ty - 75, chassis_bottom_z_mm + chassis_height_mm - 20])
                cube([340, 150, (boom_pivot_z_mm + 110) - (chassis_bottom_z_mm + chassis_height_mm - 20)]);
            translate([boom_pivot_x_mm, sy * boom_arm_y_mm, boom_pivot_z_mm])
                rotate([90, 0, 0])
                    cylinder(d = 190, h = 155, center = true);
        }
    }
    // Central 45 kWh modular battery bay: 8x 48 V / 5 kWh (4x 2S/96 V traction) + 1x 48 V / 5 kWh aux brick in 3x3 rack.
    bat_x0 = -600;
    bat_z0 = chassis_bottom_z_mm + chassis_height_mm - 10;
    color("DimGray")
        translate([bat_x0, -battery_bay_w_mm / 2, bat_z0])
            cube([battery_bay_l_mm, battery_bay_w_mm, battery_bay_h_mm - 60]);
    color("RoyalBlue") {
        for (ix = [0 : 2]) {
            for (iy = [0 : 2]) {
                bx = bat_x0 + 35 + ix * 305;
                by = -battery_bay_w_mm / 2 + 35 + iy * 285;
                translate([bx, by, bat_z0 + 40])
                    cube([275, 255, battery_bay_h_mm - 40]);
            }
        }
    }
    // Orange 96 V 2S HV distribution / manual LOTO disconnect enclosure on starboard side.
    color("OrangeRed")
        translate([bat_x0 + 680, -battery_bay_w_mm / 2 - 45, bat_z0 + 110])
            cube([240, 120, 290]);

    // Front-mid auxiliary 45 L/min @ 21 MPa electro-hydraulic HPU + 15 kW electric PTO bulkhead.
    hpu_x0 = 350;
    color("SteelBlue")
        translate([hpu_x0, -450, bat_z0])
            cube([480, 900, 410]);
    color("DarkOrange") {
        // Aux hydraulic pump-motor cylinder & 15 kW electric PTO motor unit.
        translate([hpu_x0 + 60, -230, bat_z0 + 410])
            rotate([0, 90, 0])
                cylinder(d = 210, h = 340);
        translate([hpu_x0 + 60, 230, bat_z0 + 410])
            rotate([0, 90, 0])
                cylinder(d = 210, h = 340);
    }
    // Pilot-operated counterbalance valve manifold & front flat-face coupler bulkhead.
    color("Silver")
        translate([hpu_x0 + 455, -340, bat_z0 + 120])
            cube([90, 680, 260]);
    // Sealed autonomy/implement PLC cabinet tucked cleanly inboard ahead of rear towers.
    color("DodgerBlue")
        translate([-300, -470, bat_z0 + 410])
            cube([460, 320, 260]);
}

module rear_soil_assay_crusher() {
    // Spans exact x = -1700 (-overall_length_mm/2) to -1700 + hopper_length_mm (-740).
    x_min = -overall_length_mm / 2;
    x_mid = x_min + hopper_length_mm / 2;
    z_base = chassis_bottom_z_mm + 40;

    // Rear bumper & crusher support cradle reaching exact x = -1700 mm.
    color("DarkSlateGray")
        translate([x_min, -480, z_base])
            cube([hopper_length_mm, 960, 390]);
    // Lower AR400 jaw/hammer mineral crusher housing + electric drive motor.
    color("Sienna")
        translate([x_min + 90, -420, z_base + 370])
            cube([hopper_length_mm - 160, 840, 360]);
    color("DarkOrange")
        translate([x_mid - 160, 405, z_base + 540])
            rotate([90, 0, 0])
                cylinder(d = 220, h = 210);
    // Flared raw-earth intake hopper feeding the jaw crusher.
    color("Goldenrod") {
        hull() {
            translate([x_min + 110, -400, z_base + 715])
                cube([hopper_length_mm - 200, 800, 30]);
            translate([x_min + 20, -hopper_width_mm / 2, z_base + hopper_height_mm - 80])
                cube([hopper_length_mm - 40, hopper_width_mm, 45]);
        }
    }
    // Interlocked crimson safety hopper grate bars over top mouth.
    color("Crimson") {
        for (gy = [-420, -210, 0, 210, 420]) {
            translate([x_min + 30, gy - 18, z_base + hopper_height_mm - 45])
                cube([hopper_length_mm - 60, 36, 48]);
        }
    }
    // Inline NIR (moisture/clay) + shuttered XRF (elemental) soil-assay sensor bridge on rear face.
    color("ForestGreen")
        translate([x_min + 2, -260, z_base + 430])
            cube([145, 520, 340]);
    color("Gold")
        translate([x_min + 12, -180, z_base + 760])
            cube([120, 360, 95]);
}

module autonomous_sensor_arch_and_safety() {
    // Unrated protective canopy arch carrying dual 3D LiDAR domes, safety beacons, and survey-truth prism mast.
    z_deck_bot = chassis_bottom_z_mm + chassis_height_mm + battery_bay_h_mm - 80;
    arch_z0 = sensor_arch_top_z_mm - 85;
    color("SlateGray") {
        for (px = [-430, 390]) {
            for (sy = [-1, 1]) {
                translate([px - 42, sy * 445 - 42, z_deck_bot])
                    cube([84, 84, arch_z0 - z_deck_bot + 20]);
            }
        }
        // Overhead sensor canopy deck.
        translate([-540, -510, arch_z0])
            cube([1040, 1020, 85]);
    }
    // Dual 3D LiDAR domes (front & rear) + corner E-stop beacons.
    color("DimGray") {
        translate([420, 0, sensor_arch_top_z_mm - 10])
            cylinder(d = 165, h = 155);
        translate([-440, 0, sensor_arch_top_z_mm - 10])
            cylinder(d = 165, h = 155);
    }
    color("Gold") {
        for (sy = [-1, 1]) {
            translate([-460, sy * 430, sensor_arch_top_z_mm - 8])
                cylinder(d = 95, h = 115);
            translate([420, sy * 430, sensor_arch_top_z_mm - 8])
                cylinder(d = 95, h = 115);
        }
    }
    // Central survey-truth total-station prism & RTK GNSS mast reaching exact z = overall_height_mm (2200 mm).
    color("Silver")
        translate([-20, 0, sensor_arch_top_z_mm - 10])
            cylinder(d = 85, h = overall_height_mm - sensor_arch_top_z_mm - 35);
    color("ForestGreen")
        translate([-110, -110, overall_height_mm - 50])
            cube([220, 220, 50]);

    // Four corner safety-rated 1.35 m proximity scanner pods and chassis E-stop stations.
    color("Crimson") {
        for (sy = [-1, 1]) {
            translate([830, sy * 440 - 45, 760])
                cube([95, 90, 120]);
            translate([-overall_length_mm / 2 + 12, sy * 455 - 45, 720])
                cube([95, 90, 120]);
        }
    }
}

module boom_and_helical_pile_driver() {
    // Twin HSS 180x100x8 mm cantilevered loader boom arms rotating around (boom_pivot_x_mm, boom_pivot_z_mm).
    for (sy = [-1, 1]) {
        ay = sy * boom_arm_y_mm;
        color("DarkOrange") {
            translate([boom_pivot_x_mm, ay, boom_pivot_z_mm])
                rotate([0, -boom_lift_deg, 0]) {
                    beam_between([0, 0, 0], [elbow_local_x, 0, elbow_local_z], boom_width_mm, boom_depth_mm);
                    beam_between([elbow_local_x, 0, elbow_local_z], [boom_tip_dx_mm, 0, boom_tip_dz_mm], boom_width_mm, boom_depth_mm);
                    // Elbow & tip pin bosses.
                    translate([elbow_local_x, 0, elbow_local_z])
                        rotate([90, 0, 0])
                            cylinder(d = 185, h = boom_width_mm + 24, center = true);
                    translate([boom_tip_dx_mm, 0, boom_tip_dz_mm])
                        rotate([90, 0, 0])
                            cylinder(d = 155, h = boom_width_mm + 24, center = true);
                }
        }
        // Hydraulic boom lift cylinder tracking chassis lower lug -> rotated boom elbow lug.
        cyl_base = [boom_pivot_x_mm + 340, ay, chassis_bottom_z_mm + 340];
        cyl_top = [elbow_world_x - 30, ay, elbow_world_z - 75];
        mid_pt = [
            cyl_base[0] + (cyl_top[0] - cyl_base[0]) * 0.58,
            ay,
            cyl_base[2] + (cyl_top[2] - cyl_base[2]) * 0.58
        ];
        color("DarkSlateGray")
            cyl_between(cyl_base, mid_pt, 118);
        color("Silver")
            cyl_between(mid_pt, cyl_top, 72);
    }

    // Cross-torque tube tying left & right HSS boom arms cleanly inboard of tip.
    tx = boom_pivot_x_mm + 1440 * cos(boom_lift_deg) - (-280) * sin(boom_lift_deg);
    tz = boom_pivot_z_mm + 1440 * sin(boom_lift_deg) + (-280) * cos(boom_lift_deg);
    color("DarkOrange")
        translate([tx, 0, tz])
            rotate([90, 0, 0])
                cylinder(d = 145, h = 2 * boom_arm_y_mm + 20, center = true);

    // Front universal-style quick-attach plate & rotary helical-pile / earth-auger driver carriage.
    // Self-levels slightly during lift and stays perfectly plumb at boom_lift_frac=0, auger_tilt_frac=0.
    qa_pitch_deg = -boom_lift_deg * 0.20;
    translate([tip_world_x, 0, tip_world_z])
        rotate([0, qa_pitch_deg, 0]) {
            // Quick-attach mounting plate (x local = 0..75 mm -> world 1200..1275 mm at home).
            color("FireBrick")
                translate([-10, -qa_plate_width_mm / 2, -qa_plate_height_mm / 2])
                    cube([qa_plate_thick_mm + 10, qa_plate_width_mm, qa_plate_height_mm]);
            // Quick-attach hydraulic locking pin housings.
            color("DimGray") {
                for (sy = [-1, 1]) {
                    translate([55, sy * 360 - 45, -180])
                        cube([75, 90, 360]);
                }
            }
            // Articulated helical-pile / earth-auger driver carriage pivoting by auger_tilt_deg.
            translate([120, 0, 120])
                rotate([0, auger_tilt_deg, 0]) {
                    // Structural yoke & front bumper guard reaching exact x = +1700 mm (local +380 mm from 1320).
                    color("SteelBlue") {
                        translate([-55, -280, -140])
                            cube([435, 560, 110]);
                        translate([-55, -280, 320])
                            cube([435, 560, 95]);
                        for (sy = [-1, 1]) {
                            translate([300, sy * 240 - 40, -140])
                                cube([80, 80, 555]);
                        }
                    }
                    // High-torque planetary helical-pile rotary drive gearbox + 15 kW PTO / hydraulic motor head.
                    color("DarkOrange")
                        translate([160, 0, 160])
                            cylinder(d = auger_drive_dia_mm, h = 380);
                    color("DimGray")
                        translate([160, 0, -40])
                            cylinder(d = 190, h = 220);
                    // Vertical helical-pile / earth-auger shaft, 6 stepped flighting rings & pilot bit (auger_length_mm = 1150).
                    color("Silver") {
                        translate([160, 0, 350 - auger_length_mm])
                            cylinder(d1 = 42, d2 = 110, h = 150);
                        translate([160, 0, 490 - auger_length_mm])
                            cylinder(d = 110, h = auger_length_mm - 480);
                    }
                    color("SlateGray") {
                        for (k = [0 : 5]) {
                            translate([160, 0, 520 - auger_length_mm + k * 115])
                                cylinder(d = auger_diameter_mm, h = 34);
                        }
                    }
                }
        }
}

module acms_v2_m_earth_concept() {
    track_pod(-1);
    track_pod(1);
    chassis_and_energy_bay();
    rear_soil_assay_crusher();
    autonomous_sensor_arch_and_safety();
    boom_and_helical_pile_driver();
}

acms_v2_m_earth_concept();

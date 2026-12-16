// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG5-CLOSED-LOOP-ROOM CONCEPT ENVELOPE ONLY (6000 x 4500 x 3800 mm 1:1 Closed-Loop Proof Room).
// Exact vertical stack: 200 mm slab + 2700 mm coupled 3-pier walls (L_u = 2900 mm PT tendons) + 650 mm vault
// rise (3350 mm clear crown) + 250 mm voussoir thickness = 3800 mm exact, with parabolic gable spandrel closures,
// arch-contact folding vault centering, dry-gasket glazing (Head #5), and east SPINE-2700 corridor with 3 MEP bays
// centered cleanly inside each 1500 mm pier bay (300 mm clear of S235 fuse joints).
// NOT fabrication CAD, NOT structurally validated, NOT a seismic or occupancy building permit release.

include <parameters.scad>

$fn = visual_detail;

room_x_min = -overall_length_mm / 2;                            // -3000 mm
room_x_max = room_x_min + vault_span_mm;                        // +1500 mm
spine_x_max = room_x_max + spine_aisle_mm;                      // +3000 mm
room_y_min = -overall_width_mm / 2;                             // -2250 mm
room_y_max = overall_width_mm / 2;                              // +2250 mm
pier_pitch_y = overall_width_mm / pier_count;                   // 1500 mm
pier_solid_y = pier_pitch_y - fuse_gap_mm;                      // 1484 mm
spring_z = slab_thick_mm + wall_height_mm;                      // 2900 mm exact (2900 + 650 + 250 = 3800 mm)
center_drop = vault_centering_frac * 200;
fuse_pull = fuse_swap_frac * 120;

module foundation_and_coupled_walls() {
    // Foundation datum slab (exact 6000 x 4500 mm footprint, z = 0..200 mm)
    color("SlateGray")
        translate([room_x_min, room_y_min, 0])
            cube([overall_length_mm, overall_width_mm, slab_thick_mm]);

    // West & East coupled 3-pier dry-stacked 350 mm walls (z = 190..2900, overlapping 10 mm into slab)
    color("BurlyWood") {
        for (i = [0 : pier_count - 1]) {
            py = room_y_min + i * pier_pitch_y + (i == 0 ? 0 : fuse_gap_mm / 2);
            plen = (i == 0 || i == pier_count - 1) ? (pier_pitch_y - fuse_gap_mm / 2) : pier_solid_y;
            // West exterior pier
            translate([room_x_min, py, slab_thick_mm - 10])
                cube([wall_thick_mm, plen, wall_height_mm + 10]);
            // East shared partition pier (bounding vault & spine bay)
            translate([room_x_max - wall_thick_mm, py, slab_thick_mm - 10])
                cube([wall_thick_mm, plen, wall_height_mm + 10]);
        }
        // North solid end wall (up to spring_z = 2900 mm)
        translate([room_x_min + wall_thick_mm - 6, room_y_max - wall_thick_mm, slab_thick_mm - 10])
            cube([vault_span_mm - 2 * wall_thick_mm + 12, wall_thick_mm, wall_height_mm + 10]);
        // South end wall with 1200 x 2100 mm dry-gasket glazing opening centered at x = -750 mm
        difference() {
            translate([room_x_min + wall_thick_mm - 6, room_y_min, slab_thick_mm - 10])
                cube([vault_span_mm - 2 * wall_thick_mm + 12, wall_thick_mm, wall_height_mm + 10]);
            translate([-750 - glazing_w_mm / 2, room_y_min - 10, slab_thick_mm + 350])
                cube([glazing_w_mm, wall_thick_mm + 20, glazing_h_mm]);
        }
        // Parabolic gable spandrel end-closure panels sealing North & South lunettes under vault intrados (<=0.60 ACH50)
        segs = 10;
        for (k = [0 : segs - 1]) {
            u0 = k / segs;
            u1 = (k + 1) / segs;
            x0 = room_x_min + wall_thick_mm - 6 + u0 * (vault_span_mm - 2 * wall_thick_mm + 12);
            x1 = room_x_min + wall_thick_mm - 6 + u1 * (vault_span_mm - 2 * wall_thick_mm + 12);
            u0v = (x0 - room_x_min) / vault_span_mm;
            u1v = (x1 - room_x_min) / vault_span_mm;
            z0 = spring_z + 4 * vault_rise_mm * u0v * (1 - u0v) + 12;
            z1 = spring_z + 4 * vault_rise_mm * u1v * (1 - u1v) + 12;
            for (gy = [room_y_min + 25, room_y_max - wall_thick_mm + 25]) {
                hull() {
                    translate([x0, gy, spring_z - 12])
                        cube([20, wall_thick_mm - 50, max(20, z0 - spring_z + 12)]);
                    translate([x1 - 20, gy, spring_z - 12])
                        cube([20, wall_thick_mm - 50, max(20, z1 - spring_z + 12)]);
                }
            }
        }
    }

    // Dry-gasket recycled-Al glazing cassette (Head #5) seated inside South opening
    color("LightSkyBlue")
        translate([-750 - glazing_w_mm / 2 - 12, room_y_min + 60, slab_thick_mm + 338])
            cube([glazing_w_mm + 24, 180, glazing_h_mm + 24]);

    // Central unbonded recycled EAF PT steel tendons (L_u = 2900 mm exact: z = 0..2900 mm)
    // Top 200 x 200 x 50 mm anchor plates recessed cleanly flush at spring_z (z = 2850..2900 mm, zero vault collision)
    color("Crimson") {
        for (wx = [room_x_min + wall_thick_mm / 2, room_x_max - wall_thick_mm / 2]) {
            for (i = [0 : pier_count - 1]) {
                yc = room_y_min + (i + 0.5) * pier_pitch_y;
                translate([wx, yc, 10])
                    cylinder(d = 38, h = spring_z - 20);
                translate([wx - 100, yc - 100, spring_z - 50])
                    cube([200, 200, 50]);
            }
        }
    }

    // Replaceable bolted mild-steel S235 O-connector seismic shear fuses bridging vertical pier joints (jy = -750, +750)
    color("DodgerBlue") {
        for (i = [1 : pier_count - 1]) {
            jy = room_y_min + i * pier_pitch_y;
            for (fz = [950, 2050]) {
                // West wall fuse (first bottom fuse previews extraction via fuse_swap_frac inside envelope)
                pull_x = (i == 1 && fz == 950) ? fuse_pull : 0;
                translate([room_x_min + 60 + pull_x, jy - 70, fz - 55])
                    cube([240, 140, 110]);
                // East wall fuse
                translate([room_x_max - wall_thick_mm + 50, jy - 70, fz - 55])
                    cube([240, 140, 110]);
            }
        }
    }
}

module funicular_vault_and_centering() {
    // 10-segment parabolic funicular compression vault rising from spring_z (2900) to exact overall_height_mm (3800)
    // Crown extrados at u = 0.5 reaches z = spring_z + vault_rise_mm + vault_thick_mm = 3800 mm exact
    segs = 10;
    color("Sienna") {
        for (k = [0 : segs - 1]) {
            u0 = k / segs;
            u1 = (k + 1) / segs;
            x0 = room_x_min + u0 * vault_span_mm;
            x1 = room_x_min + u1 * vault_span_mm;
            z0 = spring_z + 4 * vault_rise_mm * u0 * (1 - u0);
            z1 = spring_z + 4 * vault_rise_mm * u1 * (1 - u1);
            hull() {
                translate([x0, room_y_min + 20, z0])
                    cube([24, overall_width_mm - 40, vault_thick_mm]);
                translate([x1 - 24, room_y_min + 20, z1])
                    cube([24, overall_width_mm - 40, vault_thick_mm]);
            }
        }
    }

    // Horizontal recycled EAF springing tie-rods (3 sets @ 1.50 m spacing) anchored across vault springing
    color("DarkRed") {
        for (ty = [-1500, 0, 1500]) {
            translate([room_x_min + 80, ty, spring_z + 30])
                rotate([0, 90, 0])
                    cylinder(d = 32, h = vault_span_mm - 160);
        }
    }

    // Reusable folding steel arch-truss vault centering carriage: top arch rib contacts vault intrados at frac=0.0
    // and drops cleanly 200 mm at frac=1.0
    color("Teal") {
        for (cy = [-1400, 1400]) {
            // Horizontal tie beam + vertical jack posts
            translate([room_x_min + wall_thick_mm + 40, cy - 45, spring_z - 120 - center_drop])
                cube([vault_span_mm - 2 * wall_thick_mm - 80, 90, 100]);
            for (sx = [room_x_min + wall_thick_mm + 90, room_x_max - wall_thick_mm - 170]) {
                translate([sx, cy - 40, slab_thick_mm - 8])
                    cube([80, 80, spring_z - 110 - center_drop - slab_thick_mm + 8]);
            }
            // Parabolic upper centering arch ribs contacting vault intrados cleanly at vault_centering_frac=0.0
            for (k = [1 : segs - 2]) {
                u0 = k / segs;
                u1 = (k + 1) / segs;
                x0 = room_x_min + u0 * vault_span_mm;
                x1 = room_x_min + u1 * vault_span_mm;
                z0 = spring_z + 4 * vault_rise_mm * u0 * (1 - u0) - 90 - center_drop;
                z1 = spring_z + 4 * vault_rise_mm * u1 * (1 - u1) - 90 - center_drop;
                hull() {
                    translate([x0, cy - 35, z0])
                        cube([24, 70, 90]);
                    translate([x1 - 24, cy - 35, z1])
                        cube([24, 70, 90]);
                }
            }
            // Central crown vertical strut tying centering tie beam to centering arch rib
            translate([(room_x_min + room_x_max) / 2 - 35, cy - 35, spring_z - 100 - center_drop])
                cube([70, 70, vault_rise_mm + 80]);
        }
    }
}

module integrated_spine_corridor() {
    // East 1.50 m x 4.50 m x 2.70 m clear SPINE-2700 frame & 3 modular MEP bays (THM, SSCB, HYD)
    col_w = 80;
    spine_roof_z = slab_thick_mm + 2700;  // 2900 mm clear ceiling matching wall springing
    color("DarkSlateGray") {
        for (py = [room_y_min, -750, 750, room_y_max - col_w]) {
            translate([spine_x_max - col_w, py, slab_thick_mm - 8])
                cube([col_w, col_w, spine_roof_z - slab_thick_mm + 88]);
        }
        // Top longitudinal & cross tie beams tying spine rigidly to east room wall
        translate([spine_x_max - col_w + 4, room_y_min + 4, spine_roof_z + 4])
            cube([col_w - 8, overall_width_mm - 8, 72]);
        for (py = [room_y_min + 8, room_y_max - col_w + 8]) {
            translate([room_x_max - 20, py, spine_roof_z + 8])
                cube([spine_aisle_mm - col_w + 28, col_w - 16, 64]);
        }
    }
    // 3 modular MEP cartridges centered cleanly inside each 1500 mm pier bay (yc = -1500, 0, +1500)
    // Width = 900 mm -> >= 300 mm clear separation from East S235 fuse joints at jy = -750, +750 mm!
    bay_colors = ["SandyBrown", "Gold", "MediumSeaGreen"];
    bay_w = 900;
    for (b = [0 : 2]) {
        yc = room_y_min + (b + 0.5) * pier_pitch_y;
        by = yc - bay_w / 2;
        color(bay_colors[b])
            translate([room_x_max - 10, by, slab_thick_mm + 340])
                cube([520, bay_w, 1550]);
        // Floor steel bay stanchions connecting cartridge cleanly to slab
        color("SteelBlue")
            translate([room_x_max + 20, by + 60, slab_thick_mm - 8])
                cube([440, bay_w - 120, 360]);
    }
}

module acms_v2_rig5_room_assembly() {
    foundation_and_coupled_walls();
    funicular_vault_and_centering();
    integrated_spine_corridor();
}

acms_v2_rig5_room_assembly();

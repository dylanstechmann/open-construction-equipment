// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-SPINE-2700 CONCEPT ENVELOPE ONLY (2.40 x 2.20 x 2.70 m Modular Internal Structural Service Spine).
// NOT fabrication CAD, NOT structurally validated, NOT a fire-assembly listing,
// and NOT a construction drawing. Visualization envelope only.
// Closes ENG-C04 (+405 mm / +255 mm overhead), ENG-C06 (0 mm wall recess, +300 mm aisle margin), and ACC-014 (M12 SF 9.86).

include <parameters.scad>

$fn = visual_detail;

pull_y = cartridge_pull_frac * cartridge_pull_stroke_mm;
// Mechanical interlock (SR-V2B-004): Bay 1 60-min fire shutter opens fully whenever blade cartridge extracts.
bay1_shutter_deg = (cartridge_pull_frac > 0.01) ? 115 : (shutter_open_frac * 115);
bay2_shutter_deg = shutter_open_frac * 110;

module floor_deck_aisle_and_drain_trench() {
    // Full-footprint 2400 x 2200 x 40 mm structural floor datum deck (defines exact X and Y envelope, z_min = 0.0).
    color("LightGray")
        translate([-overall_length_mm / 2, aisle_front_y_mm, 0])
            cube([overall_length_mm, overall_width_mm, floor_deck_thick_mm]);

    // Front aisle safety curb marker flush at Y = -1100 (zero aisle obstruction).
    color("DarkSlateGray")
        translate([-overall_length_mm / 2, aisle_front_y_mm, floor_deck_thick_mm - 2])
            cube([overall_length_mm, 36, 8]);

    // Optical/magnetic M-SERVE floor guidance datum stripe centered along unobstructed 1500 mm aisle.
    aisle_mid_y = aisle_front_y_mm + aisle_width_mm / 2;
    color("Gold")
        translate([-overall_length_mm / 2 + 80, aisle_mid_y - 25, floor_deck_thick_mm - 2])
            cube([overall_length_mm - 160, 50, 6]);

    // Continuous 2% sloped stainless/HDPE floor spill drain trench inside bay cavity beneath all wet joints.
    color("SteelBlue") {
        translate([-overall_length_mm / 2 + 80, bay_front_y_mm + 70, floor_deck_thick_mm - 2])
            cube([overall_length_mm - 160, 120, 34]);
        // Low raised spill-containment curb behind shutter line.
        translate([-overall_length_mm / 2 + 80, bay_front_y_mm + 64, floor_deck_thick_mm - 2])
            cube([overall_length_mm - 160, 14, 48]);
    }
    // Dual bay optical/capacitive floor leak sensor pods wired to hardwired water-shutoff relay.
    color("ForestGreen") {
        for (sx = [-1, 1]) {
            translate([sx * bay_x_center_mm - 22, bay_front_y_mm + 88, floor_deck_thick_mm + 30])
                cube([44, 40, 22]);
        }
    }
}

module structural_steel_spine_cframe() {
    // Three vertical HSS 100x100 mm rear spine stanchions (Y = +1000..+1100; 0 mm exterior wall recess) + front bay jambs.
    for (cx = [-overall_length_mm / 2 + channel_depth_mm / 2, 0, overall_length_mm / 2 - channel_depth_mm / 2]) {
        // Rear spine stanchion column seated on floor anchor baseplate up to ceiling portal beam.
        color("SlateGray") {
            translate([cx - channel_depth_mm / 2, bay_back_y_mm, floor_deck_thick_mm - 2])
                cube([channel_depth_mm, channel_depth_mm, roof_beam_z0_mm - floor_deck_thick_mm + 6]);
            // Front bay-divider jamb column strictly behind bay_front_y_mm (+400) keeping 1500 mm aisle 100% column-free.
            translate([cx - jamb_col_w_mm / 2, bay_front_y_mm, floor_deck_thick_mm - 2])
                cube([jamb_col_w_mm, jamb_col_w_mm, roof_beam_z0_mm - floor_deck_thick_mm + 6]);
        }
        // Full-span cantilevered ceiling transverse portal beam (Y = -1100..+1100, top flush at exact z = 2700 mm).
        color("SteelBlue")
            translate([cx - channel_depth_mm / 2, aisle_front_y_mm, roof_beam_z0_mm])
                cube([channel_depth_mm, overall_width_mm, roof_beam_h_mm]);
        // Overhead diagonal cantilever gusset above z = 2340 stiffening the column-free aisle ceiling beam.
        color("SteelBlue")
            translate([cx - 32, bay_front_y_mm + 16, roof_beam_z0_mm - 220])
                rotate([42, 0, 0])
                    cube([64, 72, 340]);
        // Mid-height and upper bay transverse side-frame tie rails between rear spine column and front jamb.
        color("DarkSlateGray") {
            for (rz = [240, 1080, 1940]) {
                translate([cx - 30, bay_front_y_mm + jamb_col_w_mm - 4, rz])
                    cube([60, bay_depth_mm - jamb_col_w_mm + 8, 60]);
            }
        }
    }

    // Longitudinal top spine chord, bay-front header, and front aisle ceiling fascia (top flush at exact z = 2700 mm).
    color("SteelBlue") {
        translate([-overall_length_mm / 2, bay_back_y_mm, roof_beam_z0_mm])
            cube([overall_length_mm, channel_depth_mm, roof_beam_h_mm]);
        translate([-overall_length_mm / 2, bay_front_y_mm, roof_beam_z0_mm])
            cube([overall_length_mm, channel_depth_mm, roof_beam_h_mm]);
        translate([-overall_length_mm / 2, aisle_front_y_mm, roof_beam_z0_mm])
            cube([overall_length_mm, channel_depth_mm, roof_beam_h_mm]);
    }

    // Continuous through-bolted horizontal steel spine mounting channels (ACC-014 closed: M12 Gr 8.8 SF = 9.86 >= 4.0).
    for (cz = [340, 1040, 1740]) {
        color("DimGray")
            translate([-overall_length_mm / 2 + 4, bay_back_y_mm - 44, cz - 40])
                cube([overall_length_mm - 8, 48, 80]);
    }
    // Visible M12 Grade 8.8 through-bolt bracket plates (500 mm vertical bolt pitch) on each vertical rear stanchion.
    for (cx = [-overall_length_mm / 2 + channel_depth_mm / 2, 0, overall_length_mm / 2 - channel_depth_mm / 2]) {
        color("DarkSlateGray")
            translate([cx - 46, bay_back_y_mm - 52, 740])
                cube([92, 16, 620]);
        color("Goldenrod") {
            for (bx = [-26, 26]) {
                for (bz = [800, 1300]) {
                    translate([cx + bx, bay_back_y_mm - 66, bz])
                        rotate([-90, 0, 0])
                            cylinder(d = 24, h = 24);
                }
            }
        }
    }

    // Rear bay fire-rated backing panel flush at spine channel inner face (zero penetration into exterior wall behind Y = +1100).
    color("Gainsboro")
        translate([-overall_length_mm / 2 + channel_depth_mm - 4, bay_back_y_mm + 24, floor_deck_thick_mm - 2])
            cube([overall_length_mm - 2 * channel_depth_mm + 8, 36, roof_beam_z0_mm - floor_deck_thick_mm + 4]);

    // Hardwired aisle E-stop & fire-alarm manual pull station recessed flush on center jamb face (zero aisle intrusion).
    color("Crimson")
        translate([-36, bay_front_y_mm + 4, 1140])
            cube([72, 68, 220]);
    color("Gold")
        translate([0, bay_front_y_mm + 4, 1270])
            rotate([90, 0, 0])
                cylinder(d = 46, h = 14);
}

module overhead_segregated_utility_lanes() {
    // 1. TOP ELECTRICAL LANE (z = 2420..2540): 48 V / 384 V recycled-Al DC busway + parallel OT data tray (>= 200 mm above water).
    color("DarkOrange")
        translate([-overall_length_mm / 2 + 12, bay_back_y_mm - 160, 2430])
            cube([overall_length_mm - 24, 120, 100]);
    color("RoyalBlue")
        translate([-overall_length_mm / 2 + 12, bay_back_y_mm - 240, 2445])
            cube([overall_length_mm - 24, 64, 70]);

    // 2. LOWER HYDRONIC LANE (z = 2080..2160, clear >= 260 mm below DC busway): F-SUP (blue) & F-RET (orange) PP-R headers + valves.
    color("DodgerBlue")
        translate([-overall_length_mm / 2 + 12, bay_back_y_mm - 150, 2120])
            rotate([0, 90, 0])
                cylinder(d = 52, h = overall_length_mm - 24);
    color("DarkOrange")
        translate([-overall_length_mm / 2 + 12, bay_back_y_mm - 75, 2120])
            rotate([0, 90, 0])
                cylinder(d = 52, h = overall_length_mm - 24);
    // Motorized bay water shutoff valves interlocked with floor leak sensors.
    color("Crimson") {
        for (sx = [-1, 1]) {
            translate([sx * bay_x_center_mm - 45, bay_back_y_mm - 185, 2085])
                cube([90, 130, 80]);
        }
    }

    // 3. VENTILATION TRUNK (F-AIR, z = 2220..2420) + motorized 60-min combination fire/smoke damper at center bulkhead (ACMS-IF-023).
    color("Silver")
        translate([-overall_length_mm / 2 + 12, bay_front_y_mm + 110, 2220])
            cube([overall_length_mm - 24, 220, 190]);
    // Combination 60-min fire/smoke damper collar and spring-return actuator box.
    color("Firebrick")
        translate([-110, bay_front_y_mm + 96, 2204])
            cube([220, 248, 222]);
    color("Crimson")
        translate([-70, bay_front_y_mm + 70, 2250])
            cube([140, 42, 120]);

    // 4. OVERHEAD HOIST SERVICE RAIL (z = 2470..2584, strictly inside +405 mm overhead clearance envelope over 1.80 m blades).
    color("DarkSlateGray")
        translate([-overall_length_mm / 2 + 12, bay_front_y_mm - 140, roof_beam_z0_mm - 106])
            cube([overall_length_mm - 24, 96, 110]);
}

module rear_manifold_6s_dock(bx, bz) {
    // Fixed ACMS-V2-MANIFOLD-6S 400 x 300 mm universal 6-service blind-mate plate mounted on rear spine channel.
    color("SlateGray")
        translate([bx - manifold_w_mm / 2, bay_back_y_mm - 62, bz - manifold_h_mm / 2])
            cube([manifold_w_mm, 24, manifold_h_mm]);
    // Visible corner alignment cones and 6-port bosses facing -Y into bay slot.
    color("Silver") {
        for (sx = [-1, 1]) {
            for (sz = [-1, 1]) {
                translate([bx + sx * 150, bay_back_y_mm - 60, bz + sz * 95])
                    rotate([90, 0, 0])
                        cylinder(d1 = 34, d2 = 14, h = 28);
            }
        }
    }
    color("DarkOrange")
        translate([bx - 100, bay_back_y_mm - 80, bz + 40])
            cube([60, 22, 42]); // F-PWR
    color("DodgerBlue")
        translate([bx - 80, bay_back_y_mm - 60, bz - 40])
            rotate([90, 0, 0])
                cylinder(d = 38, h = 22); // F-SUP
    color("LightSteelBlue")
        translate([bx + 80, bay_back_y_mm - 60, bz + 10])
            rotate([90, 0, 0])
                cylinder(d = 84, h = 22); // F-AIR
}

module bay1_thermal_erv_blade_and_rails() {
    bx = -bay_x_center_mm;
    rear_manifold_6s_dock(bx, 1020);

    // Fixed telescopic steel outer rail tracks bolted to Bay 1 framing.
    color("DimGray") {
        for (sx = [-1, 1]) {
            for (rz = [190, 1690]) {
                translate([bx + sx * (blade_width_mm / 2 + 24) - 18, bay_front_y_mm + 88, rz])
                    cube([36, bay_depth_mm - 120, 44]);
            }
        }
    }

    // Extractable 1.80 m tall <150 g R290/CO2 hermetic monobloc thermal + ERV blade cartridge (slides along -Y).
    translate([0, -pull_y, 0]) {
        // Telescopic inner steel slide rails moving with blade.
        color("Silver") {
            for (sx = [-1, 1]) {
                for (rz = [200, 1700]) {
                    translate([bx + sx * (blade_width_mm / 2 + 12) - 10, bay_front_y_mm + 96, rz])
                        cube([20, blade_depth_mm - 20, 26]);
                }
            }
        }
        // Main 600 x 460 x 1800 mm modular thermal + ERV blade housing (z = 90..1890; +405 mm overhead margin clear).
        color("LightSteelBlue")
            translate([bx - blade_width_mm / 2, bay_front_y_mm + 74, 90])
                cube([blade_width_mm, blade_depth_mm, cartridge_height_mm]);
        // Upper ERV cross-flow heat-recovery intake/exhaust louvered grille band.
        color("DarkSlateGray")
            translate([bx - 240, bay_front_y_mm + 68, 1280])
                cube([480, 14, 480]);
        // Hermetic <150 g R290/CO2 monobloc heat-pump compressor/coil module accent panel.
        color("Teal")
            translate([bx - 240, bay_front_y_mm + 68, 360])
                cube([480, 14, 780]);
        color("DarkOrange")
            translate([bx - 200, bay_front_y_mm + 64, 1170])
                cube([400, 14, 52]);
        // Front M-SERVE side-approach lifting pockets and ergonomic service grab handles.
        color("Gold") {
            for (sx = [-1, 1]) {
                translate([bx + sx * 245 - 20, bay_front_y_mm + 66, 200])
                    cube([40, 18, 110]);
                translate([bx + sx * 245 - 16, bay_front_y_mm + 62, 920])
                    cube([32, 18, 220]);
            }
        }
    }
}

module bay2_sscb_and_hydronic_cartridges() {
    bx = bay_x_center_mm;
    rear_manifold_6s_dock(bx, 900);

    // UPPER SLOT (z = 1120..1880): Self-testing Solid-State Circuit Breaker (SSCB) + Al DC busway metering cartridge.
    color("RoyalBlue")
        translate([bx - blade_width_mm / 2, bay_front_y_mm + 74, 1120])
            cube([blade_width_mm, blade_depth_mm, 760]);
    // Front SSCB diagnostic breaker array bezel and LOTO rotary galvanic air-gap disconnect handle.
    color("DarkSlateGray")
        translate([bx - 240, bay_front_y_mm + 68, 1220])
            cube([480, 14, 560]);
    color("LimeGreen") {
        for (i = [0 : 4]) {
            translate([bx - 190 + i * 86, bay_front_y_mm + 64, 1520])
                cube([52, 12, 160]);
        }
    }
    color("Crimson")
        translate([bx + 140, bay_front_y_mm + 62, 1280])
            cube([74, 16, 120]); // Lockable galvanic LOTO disconnect switch
    // Vertical shielded DC busway riser connecting SSCB cartridge cleanly into top electrical lane.
    color("DarkOrange")
        translate([bx - 55, bay_back_y_mm - 140, 1876])
            cube([110, 80, 560]);

    // LOWER SLOT (z = 95..1045): Modular heat-pump water heater / hydronic manifold cartridge + 10 kW fast-charge dock.
    color("SteelBlue")
        translate([bx - blade_width_mm / 2, bay_front_y_mm + 74, 95])
            cube([blade_width_mm, blade_depth_mm, 950]);
    color("DodgerBlue")
        translate([bx - 230, bay_front_y_mm + 68, 460])
            cube([460, 14, 510]);
    // Integrated 10 kW DC fast-charge dock bezel for unified 48 V 5 kWh battery bricks (0.54 h top-up).
    color("DarkOrange")
        translate([bx - 210, bay_front_y_mm + 66, 150])
            cube([420, 18, 240]);
    color("Gold")
        translate([bx - 140, bay_front_y_mm + 62, 220])
            cube([280, 12, 90]);
}

module fire_rated_bay_shutters() {
    shutter_w = bay_width_mm + 24;
    shutter_h = 1900;

    // Bay 1 Hinged 60-min fire-rated shutter door pivoted 6 mm clear of left jamb (-1104, +400), opening outward-left (-angle).
    translate([-overall_length_mm / 2 + 96, bay_front_y_mm, 0])
        rotate([0, 0, -bay1_shutter_deg]) {
            color("DimGray")
                translate([0, 4, 50])
                    cube([shutter_w, shutter_thick_mm, shutter_h]);
            // Intumescent 60-min fire-seal perimeter accent strip on outer face (flush at Y >= +400).
            color("Crimson")
                translate([24, 0, 74])
                    cube([shutter_w - 48, 8, 22]);
            color("Crimson")
                translate([24, 0, shutter_h + 4])
                    cube([shutter_w - 48, 8, 22]);
            // Recessed stainless handle bar.
            color("Silver")
                translate([shutter_w - 90, 0, 960])
                    cube([28, 12, 220]);
        }

    // Bay 2 Hinged 60-min fire-rated shutter door pivoted 6 mm clear of right jamb (+1104, +400), opening outward-right (+angle).
    translate([overall_length_mm / 2 - 96, bay_front_y_mm, 0])
        rotate([0, 0, bay2_shutter_deg]) {
            color("DimGray")
                translate([-shutter_w, 4, 50])
                    cube([shutter_w, shutter_thick_mm, shutter_h]);
            // Intumescent 60-min fire-seal perimeter accent strip on outer face (flush at Y >= +400).
            color("Crimson")
                translate([-shutter_w + 24, 0, 74])
                    cube([shutter_w - 48, 8, 22]);
            color("Crimson")
                translate([-shutter_w + 24, 0, shutter_h + 4])
                    cube([shutter_w - 48, 8, 22]);
            // Recessed stainless handle bar.
            color("Silver")
                translate([-shutter_w + 62, 0, 960])
                    cube([28, 12, 220]);
        }
}

module acms_v2_spine_2700_concept() {
    floor_deck_aisle_and_drain_trench();
    structural_steel_spine_cframe();
    overhead_segregated_utility_lanes();
    bay1_thermal_erv_blade_and_rails();
    bay2_sscb_and_hydronic_cartridges();
    fire_rated_bay_shutters();
}

acms_v2_spine_2700_concept();

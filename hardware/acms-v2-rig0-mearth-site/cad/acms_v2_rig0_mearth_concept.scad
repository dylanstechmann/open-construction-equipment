// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-RIG0-MEARTH-SITE CONCEPT ENVELOPE ONLY (6000 x 4500 x 2800 mm Multi-Soil Site Proof Rig).
// Exact envelope: 6000 mm X x 4500 mm Y x 2800 mm Z at boom_lift_frac=0.0, pile_drive_frac=0.0.
// Represents 6-archetype soil containment bay (clay/sand/caliche/peat cells), M-EARTH electric crawler
// with 1800 mm outer track stance, closed-shutter NIR/XRF assay hopper, subsurface GPR/EM scan bar,
// Dupuit-Thiem dewatering sump well, helical screw-pile drive head, and 25 kN 300 mm plate-load gantry.
// NOT fabrication CAD, NOT structurally validated, NOT a geotechnical or site permit release.

include <parameters.scad>

$fn = visual_detail;

x_min = -overall_length_mm / 2;   // -3000 mm
x_max = overall_length_mm / 2;    // +3000 mm
y_min = -overall_width_mm / 2;    // -2250 mm
y_max = overall_width_mm / 2;     // +2250 mm

// Kinematic offsets (cleanly stay within 6000x4500x2800 envelope at 0.0; clear of gantry & sump across [0,1])
boom_dz = boom_lift_frac * 320;
pile_dz = -pile_drive_frac * 350;

// Subsystem coordinates (generous physical clearances verified via CSG intersection)
crawler_cx = -950;
crawler_cy = 0;
gantry_cx = 1650;
sump_cx = 2250;
sump_cy = -1450;

module containment_pit_and_soil_bays() {
    // Full 6000 x 4500 x 200 mm containment datum slab (z = 0..200)
    color("SlateGray")
        translate([x_min, y_min, 0])
            cube([overall_length_mm, overall_width_mm, base_slab_thick_mm]);

    // Perimeter low retaining walls defining exact 6000x4500 footprint (z = 190..1100, +10 mm slab overlap)
    color("DimGray") {
        // South & North long curbs
        translate([x_min, y_min, base_slab_thick_mm - 10])
            cube([overall_length_mm, pit_wall_thick_mm, pit_wall_height_mm + 10]);
        translate([x_min, y_max - pit_wall_thick_mm, base_slab_thick_mm - 10])
            cube([overall_length_mm, pit_wall_thick_mm, pit_wall_height_mm + 10]);
        // West & East end curbs
        translate([x_min, y_min + pit_wall_thick_mm - 10, base_slab_thick_mm - 10])
            cube([pit_wall_thick_mm, overall_width_mm - 2 * pit_wall_thick_mm + 20, pit_wall_height_mm + 10]);
        translate([x_max - pit_wall_thick_mm, y_min + pit_wall_thick_mm - 10, base_slab_thick_mm - 10])
            cube([pit_wall_thick_mm, overall_width_mm - 2 * pit_wall_thick_mm + 20, pit_wall_height_mm + 10]);
    }

    // Internal compacted soil bench divider bed inside pit (z = 190..620)
    color("SaddleBrown")
        translate([x_min + pit_wall_thick_mm - 10, y_min + pit_wall_thick_mm - 10, base_slab_thick_mm - 10])
            cube([overall_length_mm - 2 * pit_wall_thick_mm + 20, overall_width_mm - 2 * pit_wall_thick_mm + 20, 430]);
}

module mearth_crawler_base() {
    soil_top_z = 620;
    // Left & Right 340 mm crawler tracks at exact 1800 mm outer stance (z = 600..1120, embedded 20 mm in soil bed)
    color("DarkSlateGray") {
        translate([crawler_cx - crawler_length_mm / 2, crawler_cy - crawler_width_mm / 2, soil_top_z - 20])
            cube([crawler_length_mm, track_shoe_w_mm, track_height_mm + 20]);
        translate([crawler_cx - crawler_length_mm / 2, crawler_cy + crawler_width_mm / 2 - track_shoe_w_mm, soil_top_z - 20])
            cube([crawler_length_mm, track_shoe_w_mm, track_height_mm + 20]);
        // Structural track cross-carbody bridging both tracks (z = 740..1120)
        translate([crawler_cx - 950, crawler_cy - crawler_width_mm / 2 + track_shoe_w_mm - 20, soil_top_z + 120])
            cube([1900, crawler_width_mm - 2 * track_shoe_w_mm + 40, 380]);
    }

    // Slewing turret, 480 V LFP battery pack, and shielded NIR/XRF assay hopper (z = 1100..1800)
    color("DarkOrange")
        translate([crawler_cx - 1050, crawler_cy - 720, soil_top_z + track_height_mm - 20])
            cube([2100, 1440, turret_height_mm + 20]);

    // Closed-shutter NIR/XRF assay hopper box on rear turret (z = 1780..2260)
    color("SteelBlue")
        translate([crawler_cx - 950, crawler_cy - 450, soil_top_z + track_height_mm + turret_height_mm - 20])
            cube([820, 900, 480]);

    // Front-mounted GPR/EM subsurface utility scanning bar (z = 720..900, well clear of moving boom)
    color("Gold") {
        // Support arms from front carbody
        translate([crawler_cx - crawler_length_mm / 2 - 420, crawler_cy - 420, soil_top_z + 180])
            cube([450, 110, 120]);
        translate([crawler_cx - crawler_length_mm / 2 - 420, crawler_cy + 310, soil_top_z + 180])
            cube([450, 110, 120]);
        // 1600 mm GPR/EM antenna array bar
        translate([crawler_cx - crawler_length_mm / 2 - 540, crawler_cy - gpr_bar_width_mm / 2, soil_top_z + 130])
            cube([160, gpr_bar_width_mm, 200]);
    }
}

module mearth_boom_and_helical_pile_head() {
    // Articulated main boom anchored into front turret (x = +100..+1100, z = 1480..2160 + boom_dz)
    // Stays strictly < x = +1280 (leaving >= 280 mm clear to gantry post at x = +1560!)
    color("Goldenrod") {
        // Boom shoulder lug anchored deeply into turret (overlaps turret even at boom_lift_frac=1.0)
        translate([crawler_cx + 850, crawler_cy - 220, 1420])
            cube([260, 440, 380 + boom_dz]);
        // Horizontal boom arm extending toward pile zone
        translate([crawler_cx + 1040, crawler_cy - 180, 1680 + boom_dz])
            cube([920, 360, 260]);
    }

    // 22 kNm rotary helical-pile auger drive head & screw-pile shaft at x = +960, y = 0
    color("Crimson")
        translate([crawler_cx + 1910, crawler_cy, 1520 + boom_dz])
            cylinder(d = 380, h = 520);

    // Helical screw-pile shaft + dual flights descending into soil bed (z = 590..240 mm, strictly inside soil bed
    // z=200..620 and >=40 mm clear of concrete slab top z=200 across full stroke [0, 1] with zero coplanar faces!)
    color("Silver") {
        // Telescoping Kelly bar sleeve keeping 100% solid connectivity across full stroke
        translate([crawler_cx + 1910, crawler_cy, 590 + pile_dz])
            cylinder(d = 120, h = 1010 + boom_dz - pile_dz);
        // Bottom helical flights
        translate([crawler_cx + 1910, crawler_cy, 690 + pile_dz])
            cylinder(d = 320, h = 45);
        translate([crawler_cx + 1910, crawler_cy, 930 + pile_dz])
            cylinder(d = 360, h = 45);
    }
}

module plate_load_gantry_and_dewatering_sump() {
    // 25 kN 300 mm plate-load reaction portal gantry at x = +1650 (exact overall_height_mm = 2800 mm!)
    // X footprint: 1560..1740 (280+ mm clear of boom/auger at max x = 1150)
    color("DarkSlateBlue") {
        // South & North gantry uprights anchored into containment slab (z = 190..2800 exact!)
        translate([gantry_cx - gantry_post_mm / 2, -1100, base_slab_thick_mm - 10])
            cube([gantry_post_mm, gantry_post_mm, overall_height_mm - base_slab_thick_mm + 10]);
        translate([gantry_cx - gantry_post_mm / 2, 1100 - gantry_post_mm, base_slab_thick_mm - 10])
            cube([gantry_post_mm, gantry_post_mm, overall_height_mm - base_slab_thick_mm + 10]);
        // Top reaction cross-beam reaching z = 2800 mm exact
        translate([gantry_cx - gantry_post_mm / 2, -1100, overall_height_mm - 220])
            cube([gantry_post_mm, 2200, 220]);
    }

    // Hydraulic 25 kN plate-load ram & 300 mm bearing disk centered at (gantry_cx, 0)
    color("Teal") {
        translate([gantry_cx, 0, 600])
            cylinder(d = plate_diam_mm, h = 80);
        translate([gantry_cx, 0, 660])
            cylinder(d = 140, h = overall_height_mm - 860);
    }

    // Dupuit-Thiem dewatering sump well & electric trash pump stand at (2250, -1450)
    color("RoyalBlue") {
        translate([sump_cx, sump_cy, base_slab_thick_mm - 10])
            cylinder(d = sump_diam_mm, h = 1120);
        // Pump discharge manifold riser
        translate([sump_cx - 80, sump_cy - 80, 1290])
            cube([160, 160, 420]);
    }
}

module acms_v2_rig0_mearth_assembly() {
    union() {
        containment_pit_and_soil_bays();
        mearth_crawler_base();
        mearth_boom_and_helical_pile_head();
        plate_load_gantry_and_dewatering_sump();
    }
}

acms_v2_rig0_mearth_assembly();

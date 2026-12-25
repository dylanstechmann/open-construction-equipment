// SPDX-License-Identifier: CERN-OHL-S-2.0
// MULTI-SCALE PARAMETRIC BUNKER CONCEPT ENVELOPE ONLY (Mini 12 m^2 / Medium 100 m^2 / Mansion 600 m^2 1L & 2L).
// NOT fabrication CAD, NOT structural/geotechnical design, NOT a habitable or protective-use rating.
// Visualization envelope only.

include <parameters.scad>

// Inspection render modes via -D: "mini_12m2", "medium_100m2", "mansion_600m2_1L", "mansion_600m2_2L"
render_mode = "mansion_600m2_1L";
$fn = visual_detail;

module bunker_enclosure(int_l, int_w, storey_h, levels, wall_t, floor_t, roof_t, has_gallery, has_spine, has_dual_egress) {
    mid_slab_t = (levels > 1) ? mansion2_slab_t_mm : 0;
    inner_total_h = levels * storey_h + (levels - 1) * mid_slab_t;
    ext_l = int_l + 2 * wall_t;
    ext_w = int_w + 2 * wall_t;
    ext_h = floor_t + inner_total_h + roof_t;
    gal_extra = has_gallery ? outer_gallery_w_mm : 0;
    gal_wall_t = has_gallery ? 250 : 0;
    pad_l = ext_l + 2 * (gal_extra + gal_wall_t);
    pad_w = ext_w + 2 * (gal_extra + gal_wall_t);

    difference() {
        union() {
            // Base foundation mat slab (z=0..floor_t)
            color("DarkGray")
                translate([-pad_l / 2, -pad_w / 2, 0])
                    cube([pad_l, pad_w, floor_t + 10]);

            // Primary hollow structural shell
            color("LightGray")
                difference() {
                    translate([-ext_l / 2, -ext_w / 2, floor_t])
                        cube([ext_l, ext_w, inner_total_h + roof_t]);
                    translate([-int_l / 2, -int_w / 2, floor_t - 5])
                        cube([int_l, int_w, inner_total_h + 5]);
                }

            // Intermediate floor slab for 2-level mansion bunker
            if (levels > 1) {
                color("Silver")
                    translate([-(int_l / 2 + 20), -(int_w / 2 + 20), floor_t + storey_h])
                        cube([int_l + 40, int_w + 40, mid_slab_t]);
                // Central vertical lift shaft core
                color("SteelBlue")
                    translate([-1100, -1100, floor_t])
                        cube([2200, 2200, inner_total_h + 10]);
            }

            // 2.0 m inspectable outer perimeter drainage gallery curb & outer retaining lining
            if (has_gallery) {
                color("SlateGray")
                    difference() {
                        translate([-pad_l / 2, -pad_w / 2, floor_t])
                            cube([pad_l, pad_w, inner_total_h * 0.75]);
                        translate([-(pad_l / 2 - gal_wall_t), -(pad_w / 2 - gal_wall_t), floor_t - 10])
                            cube([pad_l - 2 * gal_wall_t, pad_w - 2 * gal_wall_t, inner_total_h * 0.75 + 20]);
                    }
            }

            // Internal 2.70 m x 1.50 m structural service spine (zero exterior wall recess)
            if (has_spine) {
                spine_l = int_l - 2400;
                color("Teal")
                    translate([-spine_l / 2, -spine_aisle_w_mm / 2, floor_t])
                        cube([spine_l, 220, min(spine_clear_h_mm, storey_h - 100)]);
                color("Teal")
                    translate([-spine_l / 2, spine_aisle_w_mm / 2 - 220, floor_t])
                        cube([spine_l, 220, min(spine_clear_h_mm, storey_h - 100)]);
            }

            // Primary watertight access hatch bulkhead (NW corner)
            color("DarkOrange")
                translate([-(int_l / 2 - 900), -(int_w / 2 - 900), ext_h - 10])
                    cube([egress_shaft_w_mm, egress_shaft_w_mm, 1100]);

            // Remote secondary emergency egress shaft (SE opposite diagonal >= D/2)
            if (has_dual_egress) {
                color("Crimson")
                    translate([int_l / 2 - 900 - egress_shaft_w_mm, int_w / 2 - 900 - egress_shaft_w_mm, ext_h - 10])
                        cube([egress_shaft_w_mm, egress_shaft_w_mm, 1100]);
            }

            // Perimeter waterproofing HDPE crown collar marker
            color("MediumSeaGreen")
                translate([-ext_l / 2 - 40, -ext_w / 2 - 40, ext_h - 60])
                    cube([ext_l + 80, ext_w + 80, 60]);
        }

        // Optional front-half cutaway revealing interior rooms, spine, and 2.0 m drainage gallery
        if (show_cutaway) {
            translate([-pad_l / 2 - 100, -pad_w / 2 - 100, floor_t + 200])
                cube([pad_l / 2 + 100, pad_w / 2 + 100, ext_h + 1500]);
        }
    }
}

if (render_mode == "mini_12m2") {
    bunker_enclosure(mini_internal_l_mm, mini_internal_w_mm, mini_internal_h_mm, 1, mini_wall_t_mm, 250, 300, false, false, false);
} else if (render_mode == "medium_100m2") {
    bunker_enclosure(medium_internal_l_mm, medium_internal_w_mm, medium_internal_h_mm, 1, medium_wall_t_mm, 350, 400, false, true, true);
} else if (render_mode == "mansion_600m2_2L") {
    bunker_enclosure(mansion2_internal_l_mm, mansion2_internal_w_mm, mansion2_storey_h_mm, 2, mansion1_wall_t_mm, 500, 500, true, true, true);
} else {
    bunker_enclosure(mansion1_internal_l_mm, mansion1_internal_w_mm, mansion1_internal_h_mm, 1, mansion1_wall_t_mm, 450, 500, true, true, true);
}

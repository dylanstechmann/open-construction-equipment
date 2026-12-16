// SPDX-License-Identifier: CERN-OHL-S-2.0
// ACMS-V2-FEEDSTOCK-CELLS CONCEPT VISUALIZATION PARAMETERS ONLY.
// NOT fabrication dimensions, NOT structurally validated, NOT an industrial furnace or pressure-vessel release.
// Units: mm. All values are initial AI-authored display assumptions; owner review pending.

overall_length_mm = 12190;         // ISO 40-ft bay X footprint: 9270 mm process shell + 2520 mm East Stage-2 pod dock (mm)
overall_width_mm = 12200;          // 5x parallel ISO cell bay Y envelope (5 x 2440 mm pitch)
overall_height_mm = 3200;          // Yard slab (150) + 2750 mm cell shell (top 2890) + 100 mm scrubber (2990) + gantry (3042..3192)

slab_thick_mm = 150;               // Reinforced yard concrete pad thickness (mm)
cell_count = 5;                    // Standardized Stage 1-3 ISO 40-ft bays (C1..C5)
cell_pitch_y_mm = 2440;            // Transverse ISO bay pitch (mm)
cell_body_w_mm = 2120;             // Insulated process shell width leaving 320 mm service lanes (mm)
cell_height_mm = 2750;             // Process shell height (slab-embedded 10 mm -> roof top z = 2890 mm = ISO 2.89 m)
scrubber_h_mm = 110;               // Recessed roof cyclone/scrubber dome (z = 2880..2990 mm, >= 52 mm clear of bridge!)
pod_zone_len_mm = 2800;            // East Stage-2 integrated pod dock zone inside 12190 mm bay length (mm)
gantry_rail_h_mm = 170;            // Overhead container/pod transfer beam depth (rail z = 3030..3200, bridge z = 3042..3192)

// Kinematic preview parameters (0.0 = home inside exact 12190x12200x3200 mm envelope).
pod_transfer_frac = 0.0;           // Overhead pod-transfer bridge preview along X [0.0=west, 1.0=east]
kiln_door_frac = 0.0;              // C1/C3 feed-charge hatch slide preview [0.0=closed, 1.0=open inside bay]
visual_detail = 20;                // Cylinder facet count ($fn)

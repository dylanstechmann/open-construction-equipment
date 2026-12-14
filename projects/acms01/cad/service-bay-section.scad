// SPDX-License-Identifier: CERN-OHL-S-2.0
// Simulated service bay | nominal | step 9 | units: mm
view = "Rack section"; // [Assembly, Rack section]

module envelope(position, dimensions, tint, yaw=0) {
    color(tint) translate(position) rotate([0,0,yaw]) cube(dimensions, center=true);
}
module assembly() {

    envelope([6000, 3500, -170], [14000, 8000, 340], "#252f38"); // apron
    envelope([9050, 4600, -40], [6800, 4650, 140], "#728594"); // slab
    envelope([9050, 6870, 830], [6800, 160, 1650], "#728594"); // back-wall
    envelope([5780, 6690, 1230], [300, 320, 2400], "#728594"); // left-pier
    envelope([12300, 6690, 1230], [300, 320, 2400], "#728594"); // right-pier
    envelope([9040, 6690, 2420], [6800, 300, 270], "#728594"); // beam
    envelope([8850, 2400, 140], [5800, 200, 270], "#728594"); // divider-front
    envelope([1100, 1300, 6], [1320, 1030, 12], "#89c8cc"); // return-mark
    envelope([11000, 4420, 270], [2350, 950, 540], "#728594"); // service-rack
    envelope([11000, 4770, 820], [2350, 230, 970], "#728594"); // connection-panel
    envelope([9100, 6500, 1400], [5850, 150, 100], "#f6c959"); // electric-tray
    envelope([9100, 6500, 1080], [5850, 140, 120], "#4da7eb"); // water-trunk
    envelope([9100, 6460, 700], [5850, 240, 300], "#87b496"); // air-trunk
    envelope([11350, 5580, 1400], [140, 1700, 100], "#f6c959"); // electric-branch
    envelope([11050, 5580, 1080], [140, 1700, 120], "#4da7eb"); // water-branch
    envelope([10500, 5580, 830], [240, 1700, 300], "#87b496"); // air-branch
    envelope([4000, 4080, 1100], [160, 160, 2200], "#a9a7f0"); // installer-entry-post
    envelope([11150, 4080, 1100], [160, 160, 2200], "#a9a7f0"); // installer-bay-post
    envelope([7580, 4080, 2190], [7320, 150, 130], "#a9a7f0"); // installer-rail
    envelope([7800, 4000, 140], [3900, 200, 270], "#728594"); // divider-rear
    envelope([4200, 3200, 6], [1480, 1600, 12], "#89c8cc"); // floor-mark
    envelope([10145, 4240, 780], [80, 580, 460], "#728594"); // rack-left
    envelope([10855, 4240, 780], [80, 580, 460], "#728594"); // rack-right
    envelope([10500, 4240, 1030], [790, 580, 40], "#728594"); // rack-header
    envelope([10500, 4240, 530], [790, 580, 40], "#728594"); // rack-sill
    envelope([1500, 3200, 450], [1520, 1130, 650], "#eeae63"); // carrier
    envelope([4200, 4080, 2020], [400, 340, 250], "#a9a7f0"); // installer
    envelope([10500, 3200, 250], [940, 720, 440], "#56d8cc", 90); // crawler
    envelope([10500, 3200, 520], [220, 300, 230], "#56d8cc", 90); // mast
    envelope([10500, 4060.8, 610], [280, 280, 60], "#abdcee", 90); // tool
    envelope([10500, 4240, 780], [560, 510, 280], "#c4efad", 90); // original
    envelope([4200, 2330, 780], [560, 510, 280], "#c4efad"); // spare
    envelope([1500, 3640.7, 95], [1520, 248.6, 190], "#131d25"); // carrier-track-left
    envelope([1500, 2759.3, 95], [1520, 248.6, 190], "#131d25"); // carrier-track-right
    envelope([10219.2, 3200, 95], [940, 158.4, 190], "#131d25", 90); // crawler-track-left
    envelope([10780.8, 3200, 95], [940, 158.4, 190], "#131d25", 90); // crawler-track-right
}

opening_width = 630;
opening_height = 460;
cartridge_width = 510;
cartridge_height = 280;

module dimension(span, caption) {
    color("#20303a") {
        square([span, 2], center=true);
        for (a = [-1,1])
            translate([a*span/2,0]) {
                square([2, 26], center=true);
                polygon([[0,0],[-a*12,5],[-a*12,-5]]);
            }
        translate([0,13]) text(caption, size=19, halign="center");
    }
}

module rack_section() {
    // Front section at the opening, with the nominal seated module shown.
    color("#728594") difference() {
        square([opening_width+160, opening_height+80], center=true);
        square([opening_width, opening_height], center=true);
    }
    color("#9cc982") square([cartridge_width, cartridge_height], center=true);
    translate([0,opening_height/2+90])
        dimension(opening_width, str("Opening width  ",opening_width," mm"));
    translate([-opening_width/2-100,0]) rotate(90)
        dimension(opening_height, str("Opening height  ",opening_height," mm"));
    translate([0,-opening_height/2-112])
        dimension(cartridge_width, str("Cartridge width  ",cartridge_width," mm"));
    rotate(90) dimension(cartridge_height, str(cartridge_height," mm"));
}

if (view == "Rack section") rack_section(); else assembly();

// SPDX-License-Identifier: CERN-OHL-S-2.0
// Simulated room assembly | nominal | step 34 | units: mm
view = "Assembly"; // [Assembly, Dimensions]

module envelope(position, dimensions, tint, yaw=0) {
    color(tint) translate(position) rotate([0,0,yaw]) cube(dimensions, center=true);
}
module assembly() {

    envelope([3000, 2200, -100], [7000, 4900, 200], "#252f38"); // site
    envelope([3900, 3020, 16], [3800, 2760, 32], "#728594"); // room-footprint
    envelope([3600, -50, 110], [5000, 100, 220], "#728594"); // gallery-kerb
    envelope([670, 150, 95], [1000, 250, 190], "#89c8cc"); // handoff-fixture
    envelope([1280, 1520, 330], [530, 380, 660], "#89c8cc"); // spare-fixture
    envelope([400, 1580, 300], [560, 400, 600], "#89c8cc"); // return-fixture
    envelope([3900, 4310, 65], [3550, 100, 65], "#728594"); // rail-back
    envelope([2070, 3020, 65], [100, 2400, 65], "#728594"); // rail-left
    envelope([5730, 3020, 65], [100, 2400, 65], "#728594"); // rail-right
    envelope([3900, 4310, 1350], [3520, 150, 2500], "#708a9b"); // wall-back
    envelope([2070, 3040, 1350], [150, 2320, 2500], "#708a9b"); // wall-left
    envelope([5730, 3520, 1350], [150, 1480, 2500], "#708a9b"); // wall-right
    envelope([2340, 1910, 260], [360, 110, 500], "#708a9b"); // divider-left
    envelope([4270, 1910, 260], [2750, 110, 500], "#708a9b"); // divider-right
    envelope([4030, 1600, 635], [80, 320, 440], "#728594"); // rack-left
    envelope([4770, 1600, 635], [80, 320, 440], "#728594"); // rack-right
    envelope([4400, 1600, 392], [660, 320, 46], "#728594"); // rack-sill
    envelope([4400, 1600, 878], [660, 320, 46], "#728594"); // rack-header
    envelope([3900, 3450, 2660], [3780, 1860, 120], "#708a9b"); // ceiling
    envelope([3150, 1730, 2260], [2050, 100, 100], "#f6c959"); // power-tray
    envelope([3180, 2010, 2260], [100, 420, 100], "#f6c959"); // receptacle-branch
    envelope([3180, 2190, 1640], [75, 75, 1240], "#f6c959"); // power-drop
    envelope([3180, 2210, 990], [180, 80, 160], "#f6c959"); // receptacle
    envelope([3300, 2240, 190], [1420, 140, 120], "#8293ed"); // drain-trench
    envelope([2700, 1860, 190], [130, 770, 120], "#8293ed"); // drain-outlet
    envelope([3830, 2240, 430], [140, 140, 290], "#8293ed"); // sink-waste
    envelope([4400, 1880, 1090], [140, 500, 130], "#4da7eb"); // water-line
    envelope([4400, 1860, 930], [130, 75, 250], "#4da7eb"); // water-riser
    envelope([4430, 2180, 1090], [320, 130, 130], "#4da7eb"); // sink-feed
    envelope([5150, 1370, 1840], [570, 210, 220], "#87b496"); // air-duct
    envelope([5150, 1920, 1840], [300, 830, 220], "#87b496"); // room-grille
    envelope([3900, 4100, 1050], [3420, 40, 1940], "#ccc3ac"); // wall-lining
    envelope([3900, 3320, 55], [3420, 1480, 46], "#d6bea0"); // floor-finish
    envelope([2710, 2840, 530], [650, 670, 890], "#e6ecec"); // washer
    envelope([2710, 2511, 900], [640, 26, 100], "#517785"); // washer-controls
    envelope([2710, 2507, 490], [420, 35, 440], "#517785"); // washer-door
    envelope([3840, 2350, 890], [720, 490, 230], "#e6ecec"); // sink
    envelope([3840, 2350, 1008], [550, 330, 13], "#517785"); // sink-bowl
    envelope([4990, 1240, 640], [100, 130, 260], "#ccc3ac"); // cover-flange
    envelope([-780, 1980, 380], [1130, 890, 600], "#eeae63"); // carrier
    envelope([-780, 2327.1, 95], [1130, 195.8, 190], "#131d25"); // carrier-track-left
    envelope([-780, 1632.9, 95], [1130, 195.8, 190], "#131d25"); // carrier-track-right
    envelope([4400, 800, 250], [940, 720, 440], "#56d8cc", 90); // crawler
    envelope([4400, 940, 480], [310, 260, 60], "#abdcee", 90); // fork
    envelope([4119.2, 800, -155], [940, 158.4, 190], "#131d25", 90); // crawler-track-left
    envelope([4680.8, 800, -155], [940, 158.4, 190], "#131d25", 90); // crawler-track-right
    envelope([4400, 940, 635], [420, 460, 250], "#c4efad", 90); // water-original
    envelope([1280, 1520, 785], [420, 460, 250], "#c4efad", 90); // water-spare
}

room_width = 3800;
room_depth = 2760;
gallery_width = 1600;
opening_width = 660;
opening_height = 440;
stroke = 660;
clearance = 20;
room_x = 3900;
room_y = 3020;

module dimension(span, caption) {
    color("#283747") {
        square([span, 12], center=true);
        for (x = [-span/2, span/2]) translate([x, 0]) square([12, 100], center=true);
        translate([0, 72]) text(str(caption, "  ", span, " mm"), size=90, halign="center");
    }
}

module dimensions() {
    color("#dfd6c4") translate([room_x, room_y]) square([room_width, room_depth], center=true);
    color("#b9d9db") translate([room_x, gallery_width/2]) square([room_width, gallery_width], center=true);
    translate([room_x, room_y + room_depth/2 + 180]) dimension(room_width, "Room width");
    translate([room_x - room_width/2 - 180, room_y]) rotate(90) dimension(room_depth, "Room depth");
    translate([room_x - room_width/2 - 180, gallery_width/2]) rotate(90) dimension(gallery_width, "Gallery width");
    translate([room_x, gallery_width/2]) text("Service gallery", size=135, halign="center");
    translate([room_x + room_width/2 + 1220, room_y]) {
        color("#8c9da8") difference() {
            square([opening_width+190, opening_height+190], center=true);
            square([opening_width, opening_height], center=true);
        }
        translate([0, opening_height/2+240]) dimension(opening_width, "Opening width");
        translate([-opening_width/2-215, 0]) rotate(90) dimension(opening_height, "Opening height");
        translate([0,-opening_height/2-300]) dimension(stroke, "Fork stroke");
    }
}

if (view == "Dimensions") dimensions(); else assembly();

// =============================================================================
// Mariphony Coastal Acoustic & 3-Axis Vector-Sensor Node (Parametric OpenSCAD)
// =============================================================================
// Features:
//   - Main pressure-rated housing (POM/Delrin or Al 6061-T6)
//   - Integrated 3-axis MEMS/geophone vector-sensor mounting boss
//   - Dual AS568-232 O-ring radial piston seal gland grooves
//   - Modular C11000 Copper anti-biofouling shroud ring (slide-on + set screws)
//   - Hydrophone guard cage & M10 wet-mateable penetrator bulkhead
// Units: millimeters (mm)

$fn = 96;

// --- Primary Parametric Dimensions ---
housing_od = 90.0;              // Outer diameter of main housing (mm)
wall_thickness = 7.5;           // Cylinder wall thickness (mm)
housing_length = 220.0;         // Overall cylinder length (mm)
endcap_thickness = 14.0;        // Flat end-cap thickness (mm)

// --- AS568-232 O-ring Gland Parameters (Radial Piston Seal for 75 mm bore) ---
oring_cs = 3.53;                // AS568-232 (ID 69.44 mm, CS 3.53 mm, OD 76.50 mm)
oring_squeeze = 0.22;           // ~22% radial squeeze target
oring_groove_depth = oring_cs * (1 - oring_squeeze);
oring_groove_width = oring_cs * 1.35;
oring_spacing = 10.0;           // Center-to-center dual O-ring spacing (mm)

// --- Copper Anti-Biofouling Shroud Ring ---
cu_shroud_thickness = 3.0;      // C11000 copper sleeve thickness (mm)
cu_shroud_length = 55.0;        // Axial length covering acoustic window (mm)
cu_clearance = 0.25;            // Radial slip-fit clearance (mm)

// --- Acoustic Guard Cage & Bulkhead ---
cage_rods = 6;
cage_rod_d = 5.0;
cage_height = 52.0;
penetrator_bore_d = 10.2;       // M10x1.5 bulkhead penetrator clearance (mm)

// Derived geometry
housing_id = housing_od - 2 * wall_thickness;

module oring_gland_cut(radius, z_pos) {
    translate([0, 0, z_pos])
        rotate_extrude()
            translate([radius - oring_groove_depth, 0, 0])
                square([oring_groove_depth + 0.5, oring_groove_width], center = false);
}

module main_housing() {
    difference() {
        cylinder(d = housing_od, h = housing_length);
        // Internal electronics & battery bore
        translate([0, 0, endcap_thickness])
            cylinder(d = housing_id, h = housing_length - endcap_thickness + 1);
        // M10 penetrator bore on bottom bulkhead
        translate([0, 0, -1])
            cylinder(d = penetrator_bore_d, h = endcap_thickness + 2);
    }
}

module vector_sensor_endcap() {
    plug_od = housing_id - 0.15;
    plug_len = 28.0;
    difference() {
        union() {
            // Outer flange
            cylinder(d = housing_od, h = endcap_thickness);
            // Internal plug with O-ring glands
            translate([0, 0, -plug_len])
                cylinder(d = plug_od, h = plug_len);
            // 3-axis vector sensor mounting boss (top face)
            translate([0, 0, endcap_thickness])
                cylinder(d = 38.0, h = 8.0);
        }
        // Dual radial O-ring grooves on plug
        oring_gland_cut(plug_od / 2, -10);
        oring_gland_cut(plug_od / 2, -10 - oring_spacing);
        // Hydrophone coaxial feedthrough bore
        translate([0, 0, -plug_len - 1])
            cylinder(d = 6.2, h = plug_len + endcap_thickness + 10);
        // 4x M4 mounting holes on vector-sensor boss
        for (a = [0:90:270]) {
            rotate([0, 0, a])
                translate([14, 0, endcap_thickness])
                    cylinder(d = 4.2, h = 10);
        }
    }
}

module copper_antifouling_shroud() {
    shroud_id = housing_od + 2 * cu_clearance;
    shroud_od = shroud_id + 2 * cu_shroud_thickness;
    difference() {
        cylinder(d = shroud_od, h = cu_shroud_length);
        translate([0, 0, -1])
            cylinder(d = shroud_id, h = cu_shroud_length + 2);
        // 3x M4 nylon-tip set screw holes
        for (a = [0:120:240]) {
            rotate([0, 0, a])
                translate([0, 0, cu_shroud_length / 2])
                    rotate([0, 90, 0])
                        cylinder(d = 3.3, h = shroud_od);
        }
    }
}

module hydrophone_guard_cage() {
    ring_d = housing_od - 6.0;
    // Top protective ring
    translate([0, 0, cage_height])
        difference() {
            cylinder(d = ring_d, h = 6.0);
            translate([0, 0, -1])
                cylinder(d = ring_d - 12.0, h = 8.0);
        }
    // Protective cage rods
    for (i = [0:cage_rods - 1]) {
        rotate([0, 0, i * (360 / cage_rods)])
            translate([ring_d / 2 - 4.0, 0, 0])
                cylinder(d = cage_rod_d, h = cage_height);
    }
}

// --- Assembly Preview ---
color("SlateGray") main_housing();
color("DimGray") translate([0, 0, housing_length + 2]) vector_sensor_endcap();
color("Copper") translate([0, 0, housing_length - cu_shroud_length - 5]) copper_antifouling_shroud();
color("Silver") translate([0, 0, housing_length + endcap_thickness + 2]) hydrophone_guard_cage();

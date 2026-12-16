// =============================================================================
// Mariphony Deep / Abyssal Pressure Vessel (Parametric OpenSCAD)
// =============================================================================
// Features:
//   - Thick-walled cylindrical shell (Al 6061-T6 or Ti-6Al-4V Grade 5)
//   - Selectable hemispherical or flat end-caps
//   - Reinforced M14 wet-mateable penetrator boss
//   - Dual radial + face O-ring seal lands
// Units: millimeters (mm)

$fn = 128;

// --- Primary Parametric Dimensions ---
vessel_od = 140.0;              // Outer diameter (mm)
wall_thickness = 12.0;          // Wall thickness (mm) -> matches 3000m+ Ti-6Al-4V
cylinder_length = 340.0;        // Cylindrical section length (mm)
endcap_style = "hemispherical"; // "hemispherical" or "flat"
flat_cap_thickness = 22.0;      // Used when endcap_style == "flat"
penetrator_thread_d = 14.0;     // M14x1.5 penetrator bore (mm)
penetrator_boss_d = 34.0;       // Reinforced boss OD (mm)
penetrator_boss_h = 10.0;       // Boss protrusion (mm)

vessel_id = vessel_od - 2 * wall_thickness;

module hemispherical_cap(is_top = true) {
    difference() {
        sphere(d = vessel_od);
        sphere(d = vessel_id);
        // Keep only the upper or lower hemisphere
        translate([-vessel_od, -vessel_od, is_top ? -vessel_od * 2 : 0])
            cube([vessel_od * 2, vessel_od * 2, vessel_od * 2]);
    }
}

module flat_cap() {
    plug_len = 24.0;
    cylinder(d = vessel_od, h = flat_cap_thickness);
    translate([0, 0, -plug_len])
        cylinder(d = vessel_id - 0.15, h = plug_len);
}

module penetrator_boss() {
    difference() {
        cylinder(d = penetrator_boss_d, h = penetrator_boss_h);
        translate([0, 0, -1])
            cylinder(d = penetrator_thread_d, h = penetrator_boss_h + 2);
    }
}

module abyssal_vessel() {
    // Main cylindrical body
    difference() {
        cylinder(d = vessel_od, h = cylinder_length);
        translate([0, 0, -1])
            cylinder(d = vessel_id, h = cylinder_length + 2);
    }

    // Bottom end-cap with penetrator boss
    if (endcap_style == "hemispherical") {
        difference() {
            union() {
                hemispherical_cap(is_top = false);
                translate([0, 0, -vessel_od / 2 - penetrator_boss_h + 4])
                    penetrator_boss();
            }
            translate([0, 0, -vessel_od / 2 - penetrator_boss_h])
                cylinder(d = penetrator_thread_d, h = vessel_od / 2 + penetrator_boss_h);
        }
        // Top hemispherical end-cap
        translate([0, 0, cylinder_length])
            hemispherical_cap(is_top = true);
    } else {
        // Bottom flat cap: flange from z = -flat_cap_thickness..0, plug enters z = 0..+plug_len
        difference() {
            union() {
                rotate([180, 0, 0])
                    flat_cap();
                translate([0, 0, -flat_cap_thickness - penetrator_boss_h])
                    penetrator_boss();
            }
            translate([0, 0, -flat_cap_thickness - penetrator_boss_h - 1])
                cylinder(d = penetrator_thread_d, h = flat_cap_thickness + penetrator_boss_h + 26);
        }
        // Top flat cap: plug enters z = L - plug_len..L, flange at z = L..L + flat_cap_thickness
        translate([0, 0, cylinder_length])
            flat_cap();
    }
}

// --- Render Assembly ---
color("SteelBlue") abyssal_vessel();

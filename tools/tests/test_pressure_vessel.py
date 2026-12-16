import math

import pytest

from mariphony_hw_tools.pressure_vessel import (
    MATERIAL_CATALOG,
    VesselMaterial,
    analyze_pressure_vessel,
    depth_to_hydrostatic_pressure_pa,
    elastic_buckling_pressure_pa,
    lame_inner_wall_stresses,
    pressure_pa_to_depth_m,
)


def test_hydrostatic_pressure_roundtrip() -> None:
    p_pa = depth_to_hydrostatic_pressure_pa(1000.0)
    # ~10.05 MPa at 1000 m seawater
    assert 10.0e6 < p_pa < 10.2e6
    assert math.isclose(pressure_pa_to_depth_m(p_pa), 1000.0, rel_tol=1e-9)


def test_lame_inner_wall_stresses_match_analytical() -> None:
    # Closed-end cylinder: sigma_theta = -2*P*ro^2/(ro^2-ri^2), sigma_z = sigma_theta/2
    sr, stheta, sz, vm = lame_inner_wall_stresses(10.0e6, 0.05, 0.06)
    assert sr == 0.0
    assert math.isclose(stheta, 2.0 * sz, rel_tol=1e-9)
    assert math.isclose(vm, math.sqrt(3.0) * abs(sz), rel_tol=1e-9)


def test_buckling_reduces_to_long_tube_limit() -> None:
    props = MATERIAL_CATALOG[VesselMaterial.ALUMINUM_6061_T6]
    ri, ro = 0.045, 0.050
    t = ro - ri
    rm = 0.5 * (ri + ro)
    p_long_expected = (props.youngs_modulus_pa / (4.0 * (1.0 - props.poissons_ratio**2))) * (
        t / rm
    ) ** 3
    p_buck, mode_n = elastic_buckling_pressure_pa(props, ri, ro, length_m=50.0)
    assert mode_n == 2
    assert math.isclose(p_buck, p_long_expected, rel_tol=1e-3)


def test_material_depth_hierarchy() -> None:
    # For identical geometry, Ti-6Al-4V > Al 6061-T6 > POM/Delrin
    ti = analyze_pressure_vessel(VesselMaterial.TITANIUM_GRADE_5, 140.0, 12.0, 340.0)
    al = analyze_pressure_vessel(VesselMaterial.ALUMINUM_6061_T6, 140.0, 12.0, 340.0)
    pom = analyze_pressure_vessel(VesselMaterial.POM_DELRIN, 140.0, 12.0, 340.0)

    assert ti.safe_operating_depth_m > al.safe_operating_depth_m > pom.safe_operating_depth_m
    assert ti.safe_operating_depth_m > 3000.0  # Abyssal class
    assert pom.limiting_mode in {"yield", "buckling"}


def test_target_depth_safety_factor() -> None:
    res = analyze_pressure_vessel(
        VesselMaterial.POM_DELRIN,
        outer_diameter_mm=90.0,
        wall_thickness_mm=7.5,
        length_mm=220.0,
        safety_factor=2.0,
        target_depth_m=100.0,
    )
    assert res.design_safety_factor_at_target is not None
    assert res.design_safety_factor_at_target > 2.0
    assert res.safe_operating_depth_m > 100.0


def test_invalid_vessel_inputs_raise() -> None:
    with pytest.raises(ValueError, match="wall_thickness_mm"):
        analyze_pressure_vessel(VesselMaterial.POM_DELRIN, 50.0, 25.0, 200.0)
    with pytest.raises(ValueError, match="safety_factor"):
        analyze_pressure_vessel(VesselMaterial.POM_DELRIN, 90.0, 7.5, 220.0, safety_factor=0.5)

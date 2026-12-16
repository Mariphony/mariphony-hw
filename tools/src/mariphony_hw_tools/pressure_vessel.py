"""Structural mechanics calculator for underwater cylindrical pressure vessels.

Computes Lamé thick-walled cylinder stresses, von Mises yield pressure, and
Timoshenko/von Mises elastic shell buckling critical pressure for Aluminum 6061-T6,
Titanium Grade 5 (Ti-6Al-4V), and POM/Delrin housings.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from enum import StrEnum

SEAWATER_DENSITY_KG_M3: float = 1025.0
STANDARD_GRAVITY_M_S2: float = 9.80665


class VesselMaterial(StrEnum):
    """Supported pressure-vessel structural materials."""

    ALUMINUM_6061_T6 = "aluminum_6061_t6"
    TITANIUM_GRADE_5 = "titanium_grade_5"
    POM_DELRIN = "pom_delrin"


@dataclass(frozen=True)
class MaterialProperties:
    """Isotropic mechanical properties for a pressure-vessel material.

    Parameters
    ----------
    name
        Human-readable material designation.
    youngs_modulus_pa
        Young's modulus in pascals.
    poissons_ratio
        Poisson's ratio (dimensionless).
    yield_strength_pa
        0.2% offset tensile/compressive yield strength in pascals.
    density_kg_m3
        Material density in kg/m^3.
    """

    name: str
    youngs_modulus_pa: float
    poissons_ratio: float
    yield_strength_pa: float
    density_kg_m3: float


MATERIAL_CATALOG: dict[VesselMaterial, MaterialProperties] = {
    VesselMaterial.ALUMINUM_6061_T6: MaterialProperties(
        name="Aluminum 6061-T6",
        youngs_modulus_pa=68.9e9,
        poissons_ratio=0.33,
        yield_strength_pa=276.0e6,
        density_kg_m3=2700.0,
    ),
    VesselMaterial.TITANIUM_GRADE_5: MaterialProperties(
        name="Titanium Grade 5 (Ti-6Al-4V)",
        youngs_modulus_pa=113.8e9,
        poissons_ratio=0.342,
        yield_strength_pa=880.0e6,
        density_kg_m3=4430.0,
    ),
    VesselMaterial.POM_DELRIN: MaterialProperties(
        name="POM-H / Delrin Acetal",
        youngs_modulus_pa=2.9e9,
        poissons_ratio=0.35,
        yield_strength_pa=65.0e6,
        density_kg_m3=1410.0,
    ),
}


@dataclass(frozen=True)
class VesselAnalysisResult:
    """Structural analysis summary for a cylindrical pressure vessel.

    Parameters
    ----------
    material
        Material identifier.
    outer_diameter_mm
        Cylinder outer diameter in millimeters.
    wall_thickness_mm
        Cylinder wall thickness in millimeters.
    length_mm
        Unsupported cylindrical length in millimeters.
    safety_factor
        Applied design safety factor.
    yield_pressure_mpa
        External pressure causing von Mises yield at the inner wall (MPa).
    buckling_pressure_mpa
        Critical elastic shell buckling pressure (MPa).
    buckling_mode_n
        Circumferential lobe count at minimum buckling pressure.
    limiting_mode
        Governing failure mode (``"yield"`` or ``"buckling"``).
    safe_operating_pressure_mpa
        Allowable operating pressure after dividing by ``safety_factor`` (MPa).
    safe_operating_depth_m
        Safe operating seawater depth in meters.
    design_safety_factor_at_target
        Achieved safety factor if a target depth was specified, else ``None``.
    """

    material: str
    outer_diameter_mm: float
    wall_thickness_mm: float
    length_mm: float
    safety_factor: float
    yield_pressure_mpa: float
    buckling_pressure_mpa: float
    buckling_mode_n: int
    limiting_mode: str
    safe_operating_pressure_mpa: float
    safe_operating_depth_m: float
    design_safety_factor_at_target: float | None = None


def depth_to_hydrostatic_pressure_pa(depth_m: float) -> float:
    """Convert seawater depth in meters to gauge hydrostatic pressure in pascals.

    Parameters
    ----------
    depth_m
        Water depth in meters (must be >= 0).

    Returns
    -------
    float
        Hydrostatic gauge pressure in pascals.
    """
    if depth_m < 0.0:
        msg = "depth_m must be non-negative"
        raise ValueError(msg)
    return SEAWATER_DENSITY_KG_M3 * STANDARD_GRAVITY_M_S2 * depth_m


def pressure_pa_to_depth_m(pressure_pa: float) -> float:
    """Convert gauge hydrostatic pressure in pascals to seawater depth in meters.

    Parameters
    ----------
    pressure_pa
        Hydrostatic gauge pressure in pascals (must be >= 0).

    Returns
    -------
    float
        Equivalent seawater depth in meters.
    """
    if pressure_pa < 0.0:
        msg = "pressure_pa must be non-negative"
        raise ValueError(msg)
    return pressure_pa / (SEAWATER_DENSITY_KG_M3 * STANDARD_GRAVITY_M_S2)


def lame_inner_wall_stresses(
    external_pressure_pa: float,
    inner_radius_m: float,
    outer_radius_m: float,
) -> tuple[float, float, float, float]:
    """Compute Lamé thick-walled closed-end cylinder stresses at the inner wall.

    Parameters
    ----------
    external_pressure_pa
        External gauge pressure in pascals.
    inner_radius_m
        Cylinder inner radius in meters.
    outer_radius_m
        Cylinder outer radius in meters.

    Returns
    -------
    tuple[float, float, float, float]
        ``(sigma_r, sigma_theta, sigma_z, sigma_von_mises)`` in pascals.
    """
    if inner_radius_m <= 0.0 or outer_radius_m <= inner_radius_m:
        msg = "Require 0 < inner_radius_m < outer_radius_m"
        raise ValueError(msg)
    ro2 = outer_radius_m**2
    ri2 = inner_radius_m**2
    denom = ro2 - ri2

    sigma_r = 0.0
    sigma_theta = -2.0 * external_pressure_pa * ro2 / denom
    sigma_z = -external_pressure_pa * ro2 / denom

    von_mises = math.sqrt(
        0.5
        * ((sigma_theta - sigma_r) ** 2 + (sigma_r - sigma_z) ** 2 + (sigma_z - sigma_theta) ** 2)
    )
    return sigma_r, sigma_theta, sigma_z, von_mises


def elastic_buckling_pressure_pa(
    props: MaterialProperties,
    inner_radius_m: float,
    outer_radius_m: float,
    length_m: float,
    max_n: int = 24,
) -> tuple[float, int]:
    """Compute critical elastic shell buckling pressure (Timoshenko/von Mises).

    Minimizes the simply supported cylindrical shell buckling pressure over
    integer circumferential wave numbers ``n >= 2``.

    Parameters
    ----------
    props
        Material mechanical properties.
    inner_radius_m
        Cylinder inner radius in meters.
    outer_radius_m
        Cylinder outer radius in meters.
    length_m
        Unsupported cylinder length in meters.
    max_n
        Maximum circumferential lobe number to search.

    Returns
    -------
    tuple[float, int]
        ``(critical_pressure_pa, governing_mode_n)``.
    """
    if length_m <= 0.0:
        msg = "length_m must be positive"
        raise ValueError(msg)
    t = outer_radius_m - inner_radius_m
    r_m = 0.5 * (inner_radius_m + outer_radius_m)
    lam = math.pi * r_m / length_m
    lam2 = lam * lam
    lam4 = lam2 * lam2
    e = props.youngs_modulus_pa
    nu = props.poissons_ratio
    bending_coeff = (t * t) / (12.0 * r_m * r_m * (1.0 - nu * nu))

    best_p = math.inf
    best_n = 2
    for n in range(2, max_n + 1):
        n2 = float(n * n)
        membrane = lam4 / ((n2 + lam2) ** 2)
        bending = bending_coeff * ((n2 - 1.0 + lam2) ** 2)
        denom = n2 - 1.0 + 0.5 * lam2
        p_n = (e * t / r_m) * (membrane + bending) / denom
        if p_n < best_p:
            best_p = p_n
            best_n = n

    return best_p, best_n


def analyze_pressure_vessel(
    material: VesselMaterial,
    outer_diameter_mm: float,
    wall_thickness_mm: float,
    length_mm: float,
    safety_factor: float = 2.0,
    target_depth_m: float | None = None,
) -> VesselAnalysisResult:
    """Analyze yield, buckling, and safe operating depth for a cylindrical vessel.

    Parameters
    ----------
    material
        Structural material enum.
    outer_diameter_mm
        Outer diameter in millimeters.
    wall_thickness_mm
        Wall thickness in millimeters.
    length_mm
        Unsupported cylindrical length in millimeters.
    safety_factor
        Required design safety factor (must be >= 1.0).
    target_depth_m
        Optional target deployment depth in meters to evaluate achieved SF.

    Returns
    -------
    VesselAnalysisResult
        Full structural mechanics summary.
    """
    if outer_diameter_mm <= 0.0 or wall_thickness_mm <= 0.0 or length_mm <= 0.0:
        msg = "outer_diameter_mm, wall_thickness_mm, and length_mm must be positive"
        raise ValueError(msg)
    if 2.0 * wall_thickness_mm >= outer_diameter_mm:
        msg = "wall_thickness_mm must be less than outer_diameter_mm / 2"
        raise ValueError(msg)
    if safety_factor < 1.0:
        msg = "safety_factor must be >= 1.0"
        raise ValueError(msg)

    props = MATERIAL_CATALOG[material]
    r_o = (outer_diameter_mm * 1e-3) / 2.0
    r_i = r_o - (wall_thickness_mm * 1e-3)
    length_m = length_mm * 1e-3

    # Lamé yield pressure: sigma_vm(P=1) scales linearly with external pressure.
    _, _, _, vm_per_pa = lame_inner_wall_stresses(1.0, r_i, r_o)
    p_yield_pa = props.yield_strength_pa / vm_per_pa

    p_buckling_pa, mode_n = elastic_buckling_pressure_pa(props, r_i, r_o, length_m)

    if p_yield_pa <= p_buckling_pa:
        limiting_mode = "yield"
        critical_pa = p_yield_pa
    else:
        limiting_mode = "buckling"
        critical_pa = p_buckling_pa

    safe_pa = critical_pa / safety_factor
    safe_depth_m = pressure_pa_to_depth_m(safe_pa)

    achieved_sf: float | None = None
    if target_depth_m is not None:
        target_pa = depth_to_hydrostatic_pressure_pa(target_depth_m)
        achieved_sf = math.inf if target_pa == 0.0 else critical_pa / target_pa

    return VesselAnalysisResult(
        material=props.name,
        outer_diameter_mm=outer_diameter_mm,
        wall_thickness_mm=wall_thickness_mm,
        length_mm=length_mm,
        safety_factor=safety_factor,
        yield_pressure_mpa=p_yield_pa / 1e6,
        buckling_pressure_mpa=p_buckling_pa / 1e6,
        buckling_mode_n=mode_n,
        limiting_mode=limiting_mode,
        safe_operating_pressure_mpa=safe_pa / 1e6,
        safe_operating_depth_m=safe_depth_m,
        design_safety_factor_at_target=achieved_sf,
    )


def main() -> None:
    """CLI entry point for pressure vessel structural analysis."""
    parser = argparse.ArgumentParser(
        description="Calculate Lamé yield, buckling, and safe depth for cylindrical housings."
    )
    parser.add_argument(
        "--material",
        type=VesselMaterial,
        choices=list(VesselMaterial),
        default=VesselMaterial.TITANIUM_GRADE_5,
    )
    parser.add_argument("--od-mm", type=float, default=140.0)
    parser.add_argument("--wall-mm", type=float, default=12.0)
    parser.add_argument("--length-mm", type=float, default=340.0)
    parser.add_argument("--safety-factor", type=float, default=2.0)
    parser.add_argument("--target-depth-m", type=float, default=None)
    args = parser.parse_args()

    result = analyze_pressure_vessel(
        material=args.material,
        outer_diameter_mm=args.od_mm,
        wall_thickness_mm=args.wall_mm,
        length_mm=args.length_mm,
        safety_factor=args.safety_factor,
        target_depth_m=args.target_depth_m,
    )
    print(json.dumps(asdict(result), indent=2))


if __name__ == "__main__":
    main()

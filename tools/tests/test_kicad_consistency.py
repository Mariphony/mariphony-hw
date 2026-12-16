"""Verify KiCad schematic/PCB S-expression integrity, BOM parity, and GUM uncertainty."""

from __future__ import annotations

import csv
import math
import re
from pathlib import Path

from mariphony_hw_tools.calibration_bench import (
    GumUncertaintyBudget,
    compute_gum_uncertainty,
    run_bench_calibration,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
BOM_PATH = REPO_ROOT / "electronics" / "bom.csv"
SCH_PATH = REPO_ROOT / "electronics" / "kicad" / "mariphony_node.kicad_sch"
PCB_PATH = REPO_ROOT / "electronics" / "kicad" / "mariphony_node.kicad_pcb"

NON_SCHEMATIC_DESIGNATORS = {"PCB1", "MECH1", "PASSIVES"}


def _assert_balanced_sexpr(text: str) -> None:
    """Verify balanced S-expression parentheses ignoring quoted strings."""
    depth = 0
    in_string = False
    escape = False
    for ch in text:
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            assert depth >= 0, "Unbalanced closing parenthesis in KiCad S-expression"
    assert not in_string, "Unterminated string literal in KiCad S-expression"
    assert depth == 0, f"Unbalanced S-expression depth: {depth}"


def _extract_kicad_ref_values(text: str, block_tag: str) -> dict[str, str]:
    """Extract {Reference: Value} pairs from KiCad symbol or footprint blocks."""
    pattern = re.compile(
        rf'\({block_tag}\b.*?\(property "Reference" "([^"]+)"[^\n]*\)\s*'
        rf'\(property "Value" "([^"]+)"',
        re.DOTALL,
    )
    return dict(pattern.findall(text))


def _load_electrical_bom() -> dict[str, str]:
    with BOM_PATH.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return {
            row["designator"].strip(): row["part_number"].strip()
            for row in reader
            if row["designator"].strip() not in NON_SCHEMATIC_DESIGNATORS
        }


def test_kicad_schematic_and_pcb_structure_and_bom_parity() -> None:
    assert SCH_PATH.is_file(), f"Missing KiCad schematic: {SCH_PATH}"
    assert PCB_PATH.is_file(), f"Missing KiCad PCB layout: {PCB_PATH}"

    sch_text = SCH_PATH.read_text(encoding="utf-8")
    pcb_text = PCB_PATH.read_text(encoding="utf-8")

    assert sch_text.lstrip().startswith("(kicad_sch")
    assert pcb_text.lstrip().startswith("(kicad_pcb")
    _assert_balanced_sexpr(sch_text)
    _assert_balanced_sexpr(pcb_text)

    bom = _load_electrical_bom()
    sch_parts = _extract_kicad_ref_values(sch_text, "symbol")
    pcb_parts = _extract_kicad_ref_values(pcb_text, "footprint")

    assert sch_parts == bom, f"Schematic/BOM mismatch: {sch_parts} != {bom}"
    assert pcb_parts == bom, f"PCB/BOM mismatch: {pcb_parts} != {bom}"


def test_gum_uncertainty_propagation_jcgm_100_2008() -> None:
    budget = GumUncertaintyBudget(
        hydrophone_sensitivity_u_db=0.35,
        preamp_resistor_tolerance_pct=0.1,
        adc_vref_drift_ppm=50.0,
        temperature_drift_db_per_c=0.015,
        delta_temp_c=15.0,
        coverage_factor_k=2.0,
    )
    res = compute_gum_uncertainty(budget)
    rss = math.sqrt(
        res.standard_uncertainty_hydrophone_db**2
        + res.standard_uncertainty_preamp_gain_db**2
        + res.standard_uncertainty_adc_vref_db**2
        + res.standard_uncertainty_temperature_db**2
    )
    assert abs(res.combined_standard_uncertainty_db - rss) < 1e-4
    assert abs(res.expanded_uncertainty_db - 2.0 * res.combined_standard_uncertainty_db) < 1e-3

    bundle = run_bench_calibration(sensor_id="MPH-GUM-01", gum_budget=budget)
    assert bundle.calibration_curves[0].uncertainty_db == round(res.expanded_uncertainty_db, 4)
    assert "JCGM 100:2008" in bundle.calibration_curves[0].method

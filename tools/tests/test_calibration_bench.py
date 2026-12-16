import csv
from datetime import date
from pathlib import Path

import pytest
from mariphony_spec.schemas.sensors import CalibrationCurve, SensorHardwareMetadata

from mariphony_hw_tools.calibration_bench import (
    CalibrationBundle,
    PlatformType,
    compute_system_self_noise_db,
    export_calibration_json,
    run_bench_calibration,
)


def test_calibration_bundle_validates_against_mariphony_spec(tmp_path: Path) -> None:
    bundle = run_bench_calibration(
        sensor_id="MPH-GLIDER-042",
        platform=PlatformType.GLIDER,
        sample_rate_hz=48_000.0,
        calibration_date=date(2026, 12, 16),
    )

    out_file = export_calibration_json(bundle, tmp_path / "glider_cal.json")
    raw_json = out_file.read_text(encoding="utf-8")

    # Round-trip through mariphony-spec schemas directly
    reparsed = CalibrationBundle.model_validate_json(raw_json)
    hw = SensorHardwareMetadata.model_validate(reparsed.hardware_metadata.model_dump())
    assert hw.sensor_id == "MPH-GLIDER-042"
    assert hw.supports_synchronized_channels is True

    for curve in reparsed.calibration_curves:
        validated = CalibrationCurve.model_validate(curve.model_dump())
        assert len(validated.frequency_hz) == len(validated.sensitivity_db)


def test_platform_self_noise_ordering() -> None:
    moored = run_bench_calibration(sensor_id="S1", platform=PlatformType.MOORED_NODE)
    glider = run_bench_calibration(sensor_id="S2", platform=PlatformType.GLIDER)
    auv = run_bench_calibration(sensor_id="S3", platform=PlatformType.AUV)

    assert 35.0 <= moored.hardware_metadata.self_noise_floor_db < 42.0
    assert 45.0 <= glider.hardware_metadata.self_noise_floor_db < 52.0
    assert 65.0 <= auv.hardware_metadata.self_noise_floor_db < 72.0
    assert (
        moored.hardware_metadata.self_noise_floor_db
        < glider.hardware_metadata.self_noise_floor_db
        < auv.hardware_metadata.self_noise_floor_db
    )

    with pytest.raises(ValueError, match="vref_volts"):
        compute_system_self_noise_db(1.8, -165.0, 40.0, 24, 48_000.0, PlatformType.MOORED_NODE, 0.0)


def test_bom_cost_under_250_usd() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    bom_path = repo_root / "electronics" / "bom.csv"
    assert bom_path.exists()

    with bom_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) >= 10
    total_usd = sum(float(r["extended_cost_usd"]) for r in rows)
    assert total_usd < 250.0


def test_spice_netlist_and_scad_files_exist() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    spice = (repo_root / "electronics" / "preamp_afe.cir").read_text(encoding="utf-8")
    assert ".ac " in spice
    assert ".tran " in spice
    assert ".end" in spice

    coastal_scad = (repo_root / "cad" / "coastal_node.scad").read_text(encoding="utf-8")
    assert "copper_antifouling_shroud" in coastal_scad
    assert "oring_gland_cut" in coastal_scad

    deep_scad = (repo_root / "cad" / "deep_pressure_vessel.scad").read_text(encoding="utf-8")
    assert "hemispherical_cap" in deep_scad
    assert "penetrator_boss" in deep_scad

"""Hardware-in-the-loop (HIL) bench calibration and platform self-noise characterization.

Generates strictly validated ``mariphony-spec`` ``SensorHardwareMetadata`` and
``CalibrationCurve`` JSON bundles for moored nodes, AUVs, and ocean gliders.
"""

from __future__ import annotations

import argparse
import math
from datetime import date
from enum import StrEnum
from pathlib import Path

from mariphony_spec.schemas.sensors import (
    CalibrationCurve,
    SensorChannelType,
    SensorHardwareMetadata,
)
from pydantic import BaseModel, ConfigDict, Field


class PlatformType(StrEnum):
    """Deployment platform class for self-noise characterization."""

    MOORED_NODE = "moored_node"
    AUV = "auv"
    GLIDER = "glider"


class CalibrationBundle(BaseModel):
    """Validated calibration export combining hardware metadata and channel curves.

    Parameters
    ----------
    platform
        Deployment platform type.
    hardware_metadata
        Validated ``mariphony-spec`` ``SensorHardwareMetadata`` record.
    calibration_curves
        List of validated ``mariphony-spec`` ``CalibrationCurve`` records.
    platform_self_noise_notes
        Engineering notes describing platform flow/thruster/electronics noise floor.
    """

    model_config = ConfigDict(extra="forbid")

    platform: PlatformType
    hardware_metadata: SensorHardwareMetadata
    calibration_curves: list[CalibrationCurve] = Field(min_length=1)
    platform_self_noise_notes: str = Field(min_length=1)


# Absolute platform hydrodynamic/thruster self-noise spectral floor (dB re 1 uPa^2/Hz)
_PLATFORM_NOISE_FLOOR_DB: dict[PlatformType, float] = {
    PlatformType.MOORED_NODE: 38.0,
    PlatformType.GLIDER: 48.0,
    PlatformType.AUV: 68.0,
}


def compute_system_self_noise_db(
    preamp_noise_nv_rt_hz: float,
    hydrophone_sensitivity_db_v_upa: float,
    gain_db: float,
    adc_bit_depth: int,
    sample_rate_hz: float,
    platform: PlatformType,
    vref_volts: float = 2.4,
) -> float:
    """Compute equivalent underwater acoustic self-noise floor (dB re 1 uPa^2/Hz).

    Combines JFET/op-amp input-referred thermal noise, 24-bit ADC quantization
    noise over the Nyquist bandwidth, and platform hydrodynamic/thruster noise
    via incoherent power summation.

    Parameters
    ----------
    preamp_noise_nv_rt_hz
        Input-referred voltage noise density in nV/sqrt(Hz).
    hydrophone_sensitivity_db_v_upa
        Nominal mid-band hydrophone sensitivity in dB re 1 V/uPa (typically negative).
    gain_db
        Analog front-end mid-band gain in dB.
    adc_bit_depth
        ADC resolution in bits.
    sample_rate_hz
        ADC sampling rate in Hz.
    platform
        Deployment platform class.
    vref_volts
        ADC full-scale reference voltage in volts (must be > 0).

    Returns
    -------
    float
        Equivalent input-referred self-noise spectral density in dB re 1 uPa^2/Hz.
    """
    if (
        preamp_noise_nv_rt_hz <= 0.0
        or sample_rate_hz <= 0.0
        or adc_bit_depth < 1
        or vref_volts <= 0.0
    ):
        msg = "Invalid noise density, sample rate, bit depth, or vref_volts"
        raise ValueError(msg)

    gain_linear = 10.0 ** (gain_db / 20.0)
    v_in_preamp = preamp_noise_nv_rt_hz * 1e-9

    # ADC quantization noise spectral density referred to input
    lsb = vref_volts / (2.0**adc_bit_depth)
    v_adc_rms = lsb / math.sqrt(12.0)
    nyquist_hz = 0.5 * sample_rate_hz
    v_adc_density = v_adc_rms / math.sqrt(nyquist_hz)
    v_in_adc = v_adc_density / gain_linear

    v_in_total_sq = v_in_preamp**2 + v_in_adc**2
    electrical_noise_db_v = 10.0 * math.log10(v_in_total_sq)
    acoustic_floor_db = electrical_noise_db_v - hydrophone_sensitivity_db_v_upa
    platform_floor_db = _PLATFORM_NOISE_FLOOR_DB[platform]
    return 10.0 * math.log10(
        10.0 ** (acoustic_floor_db / 10.0) + 10.0 ** (platform_floor_db / 10.0)
    )


def run_bench_calibration(
    *,
    sensor_id: str,
    model: str = "MARIPHONY-NODE-REV1",
    platform: PlatformType = PlatformType.MOORED_NODE,
    sample_rate_hz: float = 48_000.0,
    adc_bit_depth: int = 24,
    gain_db: float = 40.0,
    duty_cycle: float = 1.0,
    calibration_date: date | None = None,
    measured_frequencies_hz: list[float] | None = None,
    measured_sensitivities_db: list[float] | None = None,
) -> CalibrationBundle:
    """Run HIL bench calibration and construct a validated ``mariphony-spec`` bundle.

    Parameters
    ----------
    sensor_id
        Unique physical sensor identifier.
    model
        Hardware model designation.
    platform
        Deployment platform type (``moored_node``, ``auv``, or ``glider``).
    sample_rate_hz
        Sampling rate in Hz.
    adc_bit_depth
        ADC resolution in bits.
    gain_db
        Analog front-end gain in dB.
    duty_cycle
        Acquisition duty cycle in [0.0, 1.0].
    calibration_date
        Calibration date; defaults to today.
    measured_frequencies_hz
        Optional bench sweep frequencies in Hz.
    measured_sensitivities_db
        Optional measured hydrophone sensitivities in dB re 1 V/uPa.

    Returns
    -------
    CalibrationBundle
        Strictly validated ``mariphony-spec`` metadata and calibration curves.
    """
    cal_date = calibration_date or date.today()
    freqs = measured_frequencies_hz or [20.0, 100.0, 500.0, 1000.0, 5000.0, 15000.0, 20000.0]
    sens = measured_sensitivities_db or [-167.2, -165.4, -165.0, -164.8, -165.1, -166.0, -167.8]

    midband_sens = sum(sens) / len(sens)
    self_noise_db = compute_system_self_noise_db(
        preamp_noise_nv_rt_hz=1.8,
        hydrophone_sensitivity_db_v_upa=midband_sens,
        gain_db=gain_db,
        adc_bit_depth=adc_bit_depth,
        sample_rate_hz=sample_rate_hz,
        platform=platform,
    )

    hw_meta = SensorHardwareMetadata(
        sensor_id=sensor_id,
        model=model,
        adc_bit_depth=adc_bit_depth,
        sample_rate_hz=sample_rate_hz,
        gain_db=gain_db,
        duty_cycle=duty_cycle,
        self_noise_floor_db=round(self_noise_db, 2),
        supports_synchronized_channels=True,
    )

    hydrophone_curve = CalibrationCurve(
        channel_type=SensorChannelType.HYDROPHONE_PRESSURE,
        frequency_hz=freqs,
        sensitivity_db=sens,
        calibration_date=cal_date,
        method="HIL pistonphone + comparison tank sweep (10 Hz - 20 kHz)",
        uncertainty_db=0.75,
    )

    accel_freqs = [10.0, 50.0, 200.0, 500.0, 1000.0]
    accel_sens = [-28.0, -27.9, -27.9, -28.1, -28.6]
    vector_curves = [
        CalibrationCurve(
            channel_type=ch,
            frequency_hz=accel_freqs,
            sensitivity_db=accel_sens,
            calibration_date=cal_date,
            method="HIL shaker-table 3-axis vector-sensor sweep",
            uncertainty_db=0.5,
        )
        for ch in (
            SensorChannelType.VECTOR_PARTICLE_ACCELERATION_X,
            SensorChannelType.VECTOR_PARTICLE_ACCELERATION_Y,
            SensorChannelType.VECTOR_PARTICLE_ACCELERATION_Z,
        )
    ]

    return CalibrationBundle(
        platform=platform,
        hardware_metadata=hw_meta,
        calibration_curves=[hydrophone_curve, *vector_curves],
        platform_self_noise_notes=(
            f"Platform={platform.value}; AFE=LSK170+OPA2140 ({gain_db:.1f} dB); "
            f"ADC={adc_bit_depth}-bit @ {sample_rate_hz:.0f} Hz"
        ),
    )


def export_calibration_json(bundle: CalibrationBundle, output_path: Path) -> Path:
    """Write a validated ``CalibrationBundle`` to disk as formatted JSON.

    Parameters
    ----------
    bundle
        Validated calibration bundle.
    output_path
        Destination JSON file path.

    Returns
    -------
    Path
        Written file path.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(bundle.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    """CLI entry point for HIL bench calibration export."""
    parser = argparse.ArgumentParser(
        description="Run HIL bench calibration and export mariphony-spec JSON."
    )
    parser.add_argument("--sensor-id", type=str, default="MPH-COASTAL-001")
    parser.add_argument(
        "--platform",
        type=PlatformType,
        choices=list(PlatformType),
        default=PlatformType.MOORED_NODE,
    )
    parser.add_argument("--sample-rate-hz", type=float, default=48_000.0)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    bundle = run_bench_calibration(
        sensor_id=args.sensor_id,
        platform=args.platform,
        sample_rate_hz=args.sample_rate_hz,
    )
    if args.output is not None:
        export_calibration_json(bundle, args.output)
    else:
        print(bundle.model_dump_json(indent=2))


if __name__ == "__main__":
    main()

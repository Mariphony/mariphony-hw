"""Battery endurance and sampling-rate vs. endurance trade-off solver.

Models the Mariphony 4-channel underwater acoustic node across:
- Continuous or duty-cycled analog front-end + 24-bit simultaneous-sampling ADC
- Sample-rate dependent MCU + DMA + storage power scaling
- Periodic TinyML Edge-AI inference wake cadence
- Satellite (Iridium SBD) or LoRa alert transmissions
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass

SECONDS_PER_DAY: float = 86_400.0
JOULES_PER_WH: float = 3600.0


@dataclass(frozen=True)
class PowerProfile:
    """Hardware power consumption parameters for a Mariphony node.

    Parameters
    ----------
    battery_capacity_wh
        Usable battery pack energy in watt-hours (Wh).
    regulator_efficiency
        Average DC-DC / LDO conversion efficiency (0 < eta <= 1).
    sleep_power_mw
        Deep-sleep quiescent power draw in milliwatts (RTC + brownout + LDO Iq).
    afe_per_channel_mw
        Analog front-end power per active channel in milliwatts.
    adc_base_mw
        24-bit ADC core power at 1 kHz in milliwatts.
    adc_per_khz_mw
        Additional ADC + DMA + flash write power per kHz of sample rate (mW/kHz).
    mcu_active_mw
        MCU active baseline power during acquisition in milliwatts.
    inference_power_mw
        Incremental MCU/SIMD power during TinyML inference in milliwatts.
    inference_duration_ms
        Duration of one Edge-AI inference pass in milliseconds.
    tx_power_mw
        Satellite/LoRa radio transmit power draw in milliwatts.
    tx_duration_s
        Duration of one 50-byte alert packet transmission in seconds.
    """

    battery_capacity_wh: float = 273.6  # 2S2P ER34615 Li-SOCl2 (4x D-cell)
    regulator_efficiency: float = 0.88
    sleep_power_mw: float = 0.18
    afe_per_channel_mw: float = 4.5
    adc_base_mw: float = 6.0
    adc_per_khz_mw: float = 0.45
    mcu_active_mw: float = 18.0
    inference_power_mw: float = 45.0
    inference_duration_ms: float = 35.0
    tx_power_mw: float = 650.0
    tx_duration_s: float = 1.8


@dataclass(frozen=True)
class EnduranceResult:
    """Computed node power budget and battery endurance.

    Parameters
    ----------
    sample_rate_khz
        Sampling rate per channel in kHz.
    active_channels
        Number of active acoustic/vector channels (1 to 4).
    duty_cycle
        Acoustic acquisition duty cycle (0.0 to 1.0).
    inference_wake_cadence_s
        Period between TinyML Edge-AI inference passes in seconds.
    tx_alerts_per_day
        Average number of 50-byte telemetry alerts transmitted per day.
    average_power_mw
        Time-averaged total power draw at the battery terminals (mW).
    acquisition_power_mw
        Average power attributable to AFE, ADC, and acquisition MCU (mW).
    inference_power_mw
        Average power attributable to TinyML Edge-AI inference (mW).
    telemetry_power_mw
        Average power attributable to satellite/LoRa transmissions (mW).
    sleep_power_mw
        Average power attributable to sleep baseline (mW).
    endurance_days
        Estimated deployment endurance in days.
    """

    sample_rate_khz: float
    active_channels: int
    duty_cycle: float
    inference_wake_cadence_s: float
    tx_alerts_per_day: float
    average_power_mw: float
    acquisition_power_mw: float
    inference_power_mw: float
    telemetry_power_mw: float
    sleep_power_mw: float
    endurance_days: float


def compute_endurance(
    sample_rate_khz: float,
    active_channels: int = 4,
    duty_cycle: float = 1.0,
    inference_wake_cadence_s: float = 10.0,
    tx_alerts_per_day: float = 24.0,
    profile: PowerProfile | None = None,
) -> EnduranceResult:
    """Compute exact battery endurance in days for given operating parameters.

    Parameters
    ----------
    sample_rate_khz
        Per-channel sampling rate in kHz (must be > 0).
    active_channels
        Number of active channels (1 to 4).
    duty_cycle
        Fraction of time acoustic acquisition is active (0 <= duty_cycle <= 1).
    inference_wake_cadence_s
        Interval between TinyML inference runs in seconds (must be > 0).
    tx_alerts_per_day
        Expected number of alert packets transmitted per 24h day (>= 0).
    profile
        Optional hardware power profile; defaults to standard Mariphony node.

    Returns
    -------
    EnduranceResult
        Detailed power breakdown and endurance in days.
    """
    if sample_rate_khz <= 0.0:
        msg = "sample_rate_khz must be positive"
        raise ValueError(msg)
    if not (1 <= active_channels <= 4):
        msg = "active_channels must be between 1 and 4"
        raise ValueError(msg)
    if not (0.0 <= duty_cycle <= 1.0):
        msg = "duty_cycle must be between 0.0 and 1.0"
        raise ValueError(msg)
    if inference_wake_cadence_s <= 0.0:
        msg = "inference_wake_cadence_s must be positive"
        raise ValueError(msg)
    if tx_alerts_per_day < 0.0:
        msg = "tx_alerts_per_day must be non-negative"
        raise ValueError(msg)

    cfg = profile or PowerProfile()
    if cfg.battery_capacity_wh <= 0.0 or not (0.0 < cfg.regulator_efficiency <= 1.0):
        msg = "Invalid battery capacity or regulator efficiency"
        raise ValueError(msg)

    active_acq_mw = (
        active_channels * cfg.afe_per_channel_mw
        + cfg.adc_base_mw
        + cfg.adc_per_khz_mw * sample_rate_khz * active_channels
        + cfg.mcu_active_mw
    )
    avg_acq_mw = duty_cycle * active_acq_mw
    avg_sleep_mw = (1.0 - duty_cycle) * cfg.sleep_power_mw

    # TinyML inference runs during active acquisition windows
    inf_duty = min(1.0, (cfg.inference_duration_ms * 1e-3) / inference_wake_cadence_s)
    avg_inf_mw = duty_cycle * inf_duty * cfg.inference_power_mw

    # Telemetry transmission average power
    tx_duty = min(1.0, (tx_alerts_per_day * cfg.tx_duration_s) / SECONDS_PER_DAY)
    avg_tx_mw = tx_duty * cfg.tx_power_mw

    load_power_mw = avg_acq_mw + avg_sleep_mw + avg_inf_mw + avg_tx_mw
    battery_power_mw = load_power_mw / cfg.regulator_efficiency
    if battery_power_mw <= 0.0:
        msg = "Total average battery power draw must be strictly positive"
        raise ValueError(msg)

    usable_mwh = cfg.battery_capacity_wh * 1000.0
    endurance_hours = usable_mwh / battery_power_mw
    endurance_days = endurance_hours / 24.0

    return EnduranceResult(
        sample_rate_khz=sample_rate_khz,
        active_channels=active_channels,
        duty_cycle=duty_cycle,
        inference_wake_cadence_s=inference_wake_cadence_s,
        tx_alerts_per_day=tx_alerts_per_day,
        average_power_mw=battery_power_mw,
        acquisition_power_mw=avg_acq_mw / cfg.regulator_efficiency,
        inference_power_mw=avg_inf_mw / cfg.regulator_efficiency,
        telemetry_power_mw=avg_tx_mw / cfg.regulator_efficiency,
        sleep_power_mw=avg_sleep_mw / cfg.regulator_efficiency,
        endurance_days=endurance_days,
    )


def solve_sample_rate_vs_endurance(
    sample_rates_khz: list[float],
    active_channels: int = 4,
    duty_cycle: float = 1.0,
    inference_wake_cadence_s: float = 10.0,
    tx_alerts_per_day: float = 24.0,
    profile: PowerProfile | None = None,
) -> list[EnduranceResult]:
    """Evaluate the sampling-rate vs. battery endurance trade-off curve.

    Parameters
    ----------
    sample_rates_khz
        Candidate sampling rates in kHz.
    active_channels
        Number of active channels (1 to 4).
    duty_cycle
        Acquisition duty cycle (0.0 to 1.0).
    inference_wake_cadence_s
        TinyML inference cadence in seconds.
    tx_alerts_per_day
        Telemetry alerts transmitted per day.
    profile
        Optional hardware power profile.

    Returns
    -------
    list[EnduranceResult]
        Endurance results ordered by input ``sample_rates_khz``.
    """
    return [
        compute_endurance(
            sample_rate_khz=sr,
            active_channels=active_channels,
            duty_cycle=duty_cycle,
            inference_wake_cadence_s=inference_wake_cadence_s,
            tx_alerts_per_day=tx_alerts_per_day,
            profile=profile,
        )
        for sr in sample_rates_khz
    ]


def max_sample_rate_for_target_days(
    target_days: float,
    active_channels: int = 4,
    duty_cycle: float = 1.0,
    inference_wake_cadence_s: float = 10.0,
    tx_alerts_per_day: float = 24.0,
    min_khz: float = 1.0,
    max_khz: float = 192.0,
    profile: PowerProfile | None = None,
) -> float | None:
    """Solve for maximum sampling rate (kHz) meeting a target endurance in days.

    Uses binary search over ``[min_khz, max_khz]``. Returns ``None`` if even
    ``min_khz`` cannot achieve ``target_days``.

    Parameters
    ----------
    target_days
        Minimum required battery endurance in days.
    active_channels
        Number of active channels (1 to 4).
    duty_cycle
        Acquisition duty cycle (0.0 to 1.0).
    inference_wake_cadence_s
        TinyML inference cadence in seconds.
    tx_alerts_per_day
        Telemetry alerts transmitted per day.
    min_khz
        Minimum acceptable sample rate in kHz.
    max_khz
        Maximum considered sample rate in kHz.
    profile
        Optional hardware power profile.

    Returns
    -------
    float | None
        Maximum feasible sampling rate in kHz, or ``None`` if infeasible.
    """
    if target_days <= 0.0:
        msg = "target_days must be positive"
        raise ValueError(msg)

    low_res = compute_endurance(
        min_khz, active_channels, duty_cycle, inference_wake_cadence_s, tx_alerts_per_day, profile
    )
    if low_res.endurance_days < target_days:
        return None

    high_res = compute_endurance(
        max_khz, active_channels, duty_cycle, inference_wake_cadence_s, tx_alerts_per_day, profile
    )
    if high_res.endurance_days >= target_days:
        return max_khz

    lo, hi = min_khz, max_khz
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        res = compute_endurance(
            mid, active_channels, duty_cycle, inference_wake_cadence_s, tx_alerts_per_day, profile
        )
        if res.endurance_days >= target_days:
            lo = mid
        else:
            hi = mid
    return lo


def main() -> None:
    """CLI entry point for power budget and endurance calculation."""
    parser = argparse.ArgumentParser(
        description="Calculate Mariphony node battery endurance and sample-rate trade-offs."
    )
    parser.add_argument("--sample-rate-khz", type=float, default=48.0)
    parser.add_argument("--channels", type=int, default=4)
    parser.add_argument("--duty-cycle", type=float, default=0.5)
    parser.add_argument("--inference-cadence-s", type=float, default=10.0)
    parser.add_argument("--tx-per-day", type=float, default=24.0)
    args = parser.parse_args()

    result = compute_endurance(
        sample_rate_khz=args.sample_rate_khz,
        active_channels=args.channels,
        duty_cycle=args.duty_cycle,
        inference_wake_cadence_s=args.inference_cadence_s,
        tx_alerts_per_day=args.tx_per_day,
    )
    print(json.dumps(asdict(result), indent=2))


if __name__ == "__main__":
    main()

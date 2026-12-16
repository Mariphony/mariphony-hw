import pytest

from mariphony_hw_tools.power_budget import (
    PowerProfile,
    compute_endurance,
    max_sample_rate_for_target_days,
    solve_sample_rate_vs_endurance,
)


def test_higher_sample_rate_reduces_endurance() -> None:
    curve = solve_sample_rate_vs_endurance(
        [16.0, 48.0, 96.0],
        active_channels=4,
        duty_cycle=0.5,
        inference_wake_cadence_s=10.0,
        tx_alerts_per_day=24.0,
    )
    assert len(curve) == 3
    assert curve[0].endurance_days > curve[1].endurance_days > curve[2].endurance_days
    assert curve[1].endurance_days > 100.0


def test_duty_cycle_scales_endurance() -> None:
    continuous = compute_endurance(sample_rate_khz=48.0, duty_cycle=1.0)
    duty_25 = compute_endurance(sample_rate_khz=48.0, duty_cycle=0.25)
    assert duty_25.endurance_days > continuous.endurance_days * 2.5


def test_max_sample_rate_for_target_days() -> None:
    sr = max_sample_rate_for_target_days(
        target_days=180.0,
        active_channels=4,
        duty_cycle=0.5,
    )
    assert sr is not None
    check = compute_endurance(sample_rate_khz=sr, active_channels=4, duty_cycle=0.5)
    assert check.endurance_days >= 179.9

    # Impossible target (e.g. 5000 days) returns None
    assert max_sample_rate_for_target_days(target_days=5000.0, duty_cycle=1.0) is None


def test_invalid_power_inputs() -> None:
    with pytest.raises(ValueError, match="active_channels"):
        compute_endurance(48.0, active_channels=5)
    with pytest.raises(ValueError, match="duty_cycle"):
        compute_endurance(48.0, duty_cycle=1.5)
    with pytest.raises(ValueError, match="strictly positive"):
        compute_endurance(
            48.0,
            duty_cycle=0.0,
            tx_alerts_per_day=0.0,
            profile=PowerProfile(sleep_power_mw=0.0),
        )


def test_sleep_power_continuous_at_zero_duty_cycle() -> None:
    zero_duty = compute_endurance(48.0, duty_cycle=0.0, tx_alerts_per_day=0.0)
    tiny_duty = compute_endurance(48.0, duty_cycle=1e-6, tx_alerts_per_day=0.0)
    assert abs(zero_duty.sleep_power_mw - tiny_duty.sleep_power_mw) < 1e-3
    assert abs(zero_duty.average_power_mw - tiny_duty.average_power_mw) < 1e-3

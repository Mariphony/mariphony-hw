# Copilot Instructions for `mariphony-hw`

`mariphony-hw` is the open-source underwater acoustic hardware, parametric mechanical CAD, analog front-end electronics, and ultra-low-power C11 Edge-AI firmware repository for the Mariphony ecosystem.

## Repository Layout

- `cad/` — Parametric OpenSCAD designs (`coastal_node.scad`, `deep_pressure_vessel.scad`).
- `electronics/` — Open 4-channel analog front-end SPICE netlist (`preamp_afe.cir`) and low-cost BOM (`bom.csv`).
- `firmware/` — Portable C11 (`no_std`/MCU-ready core) with CMake + host-testable `ctest` unit suite:
  - `src/ring_buffer.c/.h`: Lock-free DMA 4-channel (`P, Vx, Vy, Vz`) ring buffer with UTC/PPS millisecond timestamps.
  - `src/telemetry_packet.c/.h`: 50-byte binary satellite/LoRa alert packet with CRC-16-CCITT.
  - `src/edge_runner.c/.h`: INT8 quantized inference interface and spectral energy trigger baseline.
- `tools/` — Python hardware engineering package (`mariphony_hw_tools`):
  - `pressure_vessel.py`: Lamé thick-walled cylinder stress, von Mises yield, and elastic buckling depth calculator.
  - `power_budget.py`: Battery endurance solver (sample rate, duty cycle, TinyML wake cadence, telemetry cadence).
  - `telemetry.py`: Python encoder/decoder with byte-for-byte parity with `firmware/src/telemetry_packet.c`.
  - `calibration_bench.py`: HIL bench calibration and platform self-noise characterization exporting `mariphony-spec` `SensorHardwareMetadata` and `CalibrationCurve` JSON.

## Engineering & CI Standards

- **No fake placeholders**: Every CAD model, SPICE netlist, BOM, C11 module, and Python calculator must be syntactically valid, physically grounded, and verifiable in CI.
- **Python (`tools/`)**:
  - Use `uv` for environment management (`uv sync --extra dev` inside `tools/`).
  - Enforce `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` (strict mode), and `uv run pytest`.
  - Use NumPy-style docstrings and SI units.
  - Calibration JSON outputs must strictly validate against `mariphony_spec.schemas.sensors` (`SensorHardwareMetadata` and `CalibrationCurve`).
- **C11 Firmware (`firmware/`)**:
  - Strict C11 (`-std=c11 -Wall -Wextra -Werror -pedantic`), no dynamic allocation in core `no_std` paths.
  - Build and test with CMake and `ctest --output-on-failure`.
  - Any change to the 50-byte telemetry packet layout in `telemetry_packet.c/.h` must preserve byte-for-byte parity with `tools/src/mariphony_hw_tools/telemetry.py`.

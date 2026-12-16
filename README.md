# mariphony-hw

Open-source underwater acoustic hardware, parametric mechanical CAD, analog front-end electronics, and ultra-low-power C11 Edge-AI firmware for the **Mariphony** ecosystem.

## Subsystems

1. **`cad/`** — Parametric OpenSCAD mechanical designs:
   - `coastal_node.scad`: Coastal hydrophone + 3-axis vector-sensor housing with modular copper anti-biofouling shroud ring and AS568 O-ring gland grooves.
   - `deep_pressure_vessel.scad`: Cylindrical abyssal pressure vessel with selectable hemispherical or flat end-caps and M10/M14 penetrator boss.
2. **`electronics/`** — Open 4-channel analog front-end and BOM (`<$250` target):
   - `bom.csv`: Piezo hydrophone, ultra-low-noise JFET preamp, 3-axis MEMS accelerometer, seabed geophone header, 24-bit simultaneous-sampling ADC, STM32/ESP32-S3 MCU, LoRa/Iridium header, and PPS multi-modal trigger pin.
   - `preamp_afe.cir`: Valid SPICE netlist for the low-noise JFET charge/voltage preamplifier and 2nd-order Sallen-Key anti-aliasing filter.
3. **`firmware/`** — Portable C11 (`no_std`/MCU-ready core) with CMake + `ctest` unit suite:
   - `ring_buffer.c/.h`: Lock-free DMA 4-channel (`P, Vx, Vy, Vz`) ring buffer with UTC/PPS millisecond timestamps.
   - `telemetry_packet.c/.h`: Compact 50-byte binary satellite/LoRa acoustic alert packet with CRC-16-CCITT.
   - `edge_runner.c/.h`: INT8 quantized inference abstraction interface + spectral energy whale/vessel trigger baseline.
4. **`tools/`** — Python hardware engineering & calibration package (`mariphony_hw_tools`):
   - `pressure_vessel.py`: Lamé thick-walled cylinder stress, von Mises yield, and elastic buckling critical pressure calculator for Al 6061-T6, Ti-6Al-4V (Grade 5), and POM/Delrin.
   - `power_budget.py`: Battery endurance solver modeling sample rate vs. endurance trade-offs.
   - `telemetry.py`: Python binary telemetry encoder/decoder matching `firmware/src/telemetry_packet.c` byte-for-byte.
   - `calibration_bench.py`: HIL bench calibration & platform self-noise characterization exporting `mariphony-spec` `SensorHardwareMetadata` and `CalibrationCurve` JSON.

## Quickstart

### Python Engineering Tools
```bash
cd tools
uv sync --extra dev
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

### C11 Firmware & Host Unit Tests
```bash
cmake -S firmware -B firmware/build
cmake --build firmware/build
ctest --test-dir firmware/build --output-on-failure
```

## Licensing

- **Hardware Designs (`cad/`, `electronics/`)**: Open-source hardware licensed under **CERN-OHL-S v2** (Strongly Reciprocal).
- **Software, Firmware & Tools (`firmware/`, `tools/`)**: Licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE)).


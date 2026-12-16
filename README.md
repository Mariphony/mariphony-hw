# mariphony-hw

**Open-source 4-channel hydrophone + 3-axis vector-sensor electronics (`< $250` BOM), parametric deep-sea mechanical CAD, portable C11 Edge-AI firmware, and Python HIL calibration tools.**

Commercial underwater acoustic recorders cost thousands of dollars, omit 3-axis particle-motion vector sensing, and force researchers to retrieve physical SD cards months later without real-time alerts. `mariphony-hw` provides a fully reproducible open-hardware stack: OpenSCAD pressure housings (`cad/`), a verified SPICE JFET analog front-end and BOM (`electronics/`), a host-testable C11 `no_std`/MCU firmware core with a compact **50-byte binary satellite/LoRa telemetry packet** (`firmware/`), and Python structural, battery-endurance, and `mariphony-spec` HIL calibration tools (`tools/`).

---

## Visual Engineering Overview

### 4-Channel Node Signal Chain & 50-Byte Telemetry Packet
![4-channel hydrophone and vector-sensor hardware architecture and 50-byte binary telemetry packet layout](docs/assets/hardware_node_architecture.png)
*Complete analog-to-telemetry signal chain (`P, Vx, Vy, Vz` + PPS eDNA sync) and byte-exact 50-byte binary alert packet verified for C11 ↔ Python parity with CRC-16-CCITT integrity.*

### Battery Endurance & Deep-Sea Pressure Vessel Mechanics
![Sampling rate vs autonomous battery endurance across continuous and Edge-AI duty-cycled modes](docs/assets/endurance_vs_samplerate.png)
*Generated from `mariphony_hw_tools.power_budget`: quantifies the exact trade-off between sampling rate (kHz) and multi-month autonomous endurance with Edge-AI wake gating.*

![Safe operating depth vs wall thickness and abyssal pressure vessel CAD cross-section](docs/assets/pressure_vessel_safety.png)
*Generated from `mariphony_hw_tools.pressure_vessel` (Lamé thick-walled stress, von Mises yield, and elastic buckling) paired with the parametric `deep_pressure_vessel.scad` cross-section.*

---

## Subsystems & Architecture

```mermaid
flowchart LR
    CAD["cad/<br/>coastal_node.scad<br/>deep_pressure_vessel.scad"] --> TOOLS["tools/ (Python)<br/>pressure_vessel · power_budget<br/>telemetry · calibration_bench"]
    ELEC["electronics/<br/>bom.csv (< $250)<br/>preamp_afe.cir (SPICE)"] --> FW["firmware/ (C11 + CMake)<br/>ring_buffer · telemetry_packet<br/>edge_runner (INT8) · ctest"]
    FW <-->|"50-byte binary parity"| TOOLS
    TOOLS --> SPEC["mariphony-spec JSON<br/>SensorHardwareMetadata & CalibrationCurve"]
```

| Subsystem | Key Artifacts |
| :--- | :--- |
| **`cad/`** | `coastal_node.scad` (copper anti-biofouling ring + AS568-232 O-ring glands), `deep_pressure_vessel.scad` (hemispherical/flat caps + M14 penetrator boss) |
| **`electronics/`** | `bom.csv` (`<$250` 4-channel node BOM), `preamp_afe.cir` (JFET preamp + 2nd-order Sallen-Key Butterworth LPF, `fc = 23.74 kHz`, `~44.6 dB` total gain) |
| **`firmware/`** | Portable C11 `ring_buffer`, `telemetry_packet` (50-byte binary + CRC-16-CCITT), `edge_runner` (INT8 spectral trigger), CMake + `ctest` (3/3 host suites) |
| **`tools/`** | `pressure_vessel.py`, `power_budget.py`, `telemetry.py`, `calibration_bench.py` (incoherent platform self-noise characterization & `mariphony-spec` export) |

---

## Quickstart

### Python Engineering & Calibration Tools
```bash
cd tools
uv sync --extra dev
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest -q
```

### C11 Firmware & Host Unit Tests
```bash
cmake -S firmware -B firmware/build
cmake --build firmware/build --parallel
ctest --test-dir firmware/build --output-on-failure
```

---

## Scientific References

| Implemented Subsystem / Design Rationale | Reference |
| :--- | :--- |
| 3-axis particle-motion vector sensing alongside pressure hydrophones | Nedelec, S. L., Campbell, J., Radford, A. N., Simpson, S. D., & Merchant, N. D. (2016). Particle motion: the missing link in underwater acoustic ecology. *Methods in Ecology and Evolution*, 7(7), 836–842. https://doi.org/10.1111/2041-210X.12544 |
| Fish & invertebrate sensitivity justifying MEMS accelerometer vector channels | Popper, A. N., & Hawkins, A. D. (2018). The importance of particle motion to fishes and invertebrates. *The Journal of the Acoustical Society of America*, 143(1), 470–488. https://doi.org/10.1121/1.5021594 |
| Ocean Sound EOV calibration curve & platform self-noise metadata export | Tyack, P., et al. (2023). *Ocean Sound Essential Ocean Variable Implementation Plan*. IQOE / SCOR / POGO, Zenodo. https://doi.org/10.5281/zenodo.10067187 |
| Underwater transducer electroacoustics & hydrophone sensitivity | Urick, R. J. (1983). *Principles of Underwater Sound* (3rd ed.). McGraw-Hill; Kinsler, L. E., Frey, A. R., Coppens, A. B., & Sanders, J. V. (2000). *Fundamentals of Acoustics* (4th ed.). Wiley. |

---

## Mariphony Ecosystem

Part of the 8-repository [**Mariphony**](https://github.com/Mariphony) ecosystem:
[`mariphony-spec`](https://github.com/Mariphony/mariphony-spec) ·
[`mariphony-physics`](https://github.com/Mariphony/mariphony-physics) ·
[`mariphony-vault`](https://github.com/Mariphony/mariphony-vault) ·
[`mariphony-ai`](https://github.com/Mariphony/mariphony-ai) ·
[`mariphony-twin`](https://github.com/Mariphony/mariphony-twin) ·
[`mariphony-policy`](https://github.com/Mariphony/mariphony-policy) ·
[**`mariphony-hw`**](https://github.com/Mariphony/mariphony-hw) ·
[`mariphony-studio`](https://github.com/Mariphony/mariphony-studio)

## Licensing

- **Hardware Designs (`cad/`, `electronics/`)**: Open-source hardware licensed under **CERN-OHL-S v2** (Strongly Reciprocal).
- **Software, Firmware & Tools (`firmware/`, `tools/`)**: Licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE)).

# mariphony-hw

<p>
  <img src="https://img.shields.io/badge/release-v0.1.1-0F0F12?style=flat-square&labelColor=09090B&color=38BDF8" alt="v0.1.1" />
  <img src="https://img.shields.io/badge/BOM-%3C%24250%204--Ch%20Vector-0F0F12?style=flat-square&labelColor=09090B&color=10B981" alt="BOM <$250" />
  <img src="https://img.shields.io/badge/firmware-C11%20%2B%20CTest%20(3%2F3)-0F0F12?style=flat-square&labelColor=09090B&color=F59E0B" alt="C11 Firmware" />
  <img src="https://img.shields.io/badge/hardware-CERN--OHL--S%20v2-0F0F12?style=flat-square&labelColor=09090B&color=A1A1AA" alt="CERN-OHL-S v2" />
</p>

**Open-source 4-channel hydrophone + 3-axis vector-sensor electronics (`< $250` BOM), parametric deep-sea mechanical CAD, portable C11 Edge-AI firmware, and Python HIL calibration tools.**

![Mariphony 50-Byte Binary Satellite/LoRa Telemetry Packet Layout](docs/assets/telemetry-packet-50b.svg)

Commercial underwater acoustic recorders cost thousands of dollars, omit 3-axis particle-motion vector sensing, and lack real-time edge alerts. `mariphony-hw` delivers a complete open-hardware stack verified in CI: OpenSCAD housings (`cad/`), SPICE JFET AFE & BOM (`electronics/`), C11 `no_std`/MCU firmware with byte-exact 50-byte CRC-16 telemetry (`firmware/`), and Python structural/power/HIL calibration utilities (`tools/`).

---

## Hardware Architecture, Power & Pressure Mechanics

![4-channel hydrophone and vector-sensor hardware architecture](docs/assets/hardware_node_architecture.png)

![Sampling rate vs autonomous battery endurance across continuous and Edge-AI duty-cycled modes](docs/assets/endurance_vs_samplerate.png)
*Generated from `mariphony_hw_tools.power_budget`: quantifies sample-rate vs. multi-month autonomous endurance with Edge-AI wake gating.*

![Safe operating depth vs wall thickness and abyssal pressure vessel CAD cross-section](docs/assets/pressure_vessel_safety.png)
*Generated from `mariphony_hw_tools.pressure_vessel` (Lamé thick-walled stress, von Mises yield, and elastic buckling) paired with the parametric `deep_pressure_vessel.scad` cross-section.*

---

## Quickstart

```bash
# Python engineering & HIL calibration tools
cd tools && uv sync --extra dev && uv run pytest -q

# C11 firmware build & host unit test suite
cmake -S firmware -B firmware/build && cmake --build firmware/build --parallel && ctest --test-dir firmware/build --output-on-failure
```

<details>
<summary><strong>Subsystems &amp; File Map</strong></summary>

| Subsystem | Key Artifacts |
| :--- | :--- |
| **`cad/`** | `coastal_node.scad` (copper anti-biofouling ring + AS568-232 O-ring glands), `deep_pressure_vessel.scad` (hemispherical/flat caps + M14 penetrator boss) |
| **`electronics/`** | `bom.csv` (`<$250` 4-channel node BOM), `preamp_afe.cir` (JFET preamp + 2nd-order Sallen-Key Butterworth LPF, `fc = 23.74 kHz`, `~44.6 dB` gain) |
| **`firmware/`** | Portable C11 `ring_buffer`, `telemetry_packet` (50-byte binary + CRC-16-CCITT), `edge_runner` (INT8 spectral trigger), CMake + `ctest` (3/3 suites) |
| **`tools/`** | `pressure_vessel.py`, `power_budget.py`, `telemetry.py`, `calibration_bench.py` (`mariphony-spec` `SensorHardwareMetadata` & `CalibrationCurve` export) |

</details>

---

## Scientific References

| Implemented Subsystem / Design Rationale | Reference |
| :--- | :--- |
| 3-axis particle-motion vector sensing alongside pressure hydrophones | Nedelec, S. L., Campbell, J., Radford, A. N., Simpson, S. D., & Merchant, N. D. (2016). Particle motion: the missing link in underwater acoustic ecology. *Methods in Ecology and Evolution*, 7(7), 836–842. https://doi.org/10.1111/2041-210X.12544 |
| Fish & invertebrate sensitivity justifying MEMS accelerometer vector channels | Popper, A. N., & Hawkins, A. D. (2018). The importance of particle motion to fishes and invertebrates. *The Journal of the Acoustical Society of America*, 143(1), 470–488. https://doi.org/10.1121/1.5021594 |
| Ocean Sound EOV calibration curve & platform self-noise metadata export | Tyack, P., et al. (2023). *Ocean Sound Essential Ocean Variable Implementation Plan*. IQOE / SCOR / POGO, Zenodo. https://doi.org/10.5281/zenodo.10067187 |
| Underwater transducer electroacoustics & hydrophone sensitivity | Urick, R. J. (1983). *Principles of Underwater Sound* (3rd ed.). McGraw-Hill; Kinsler, L. E., Frey, A. R., Coppens, A. B., & Sanders, J. V. (2000). *Fundamentals of Acoustics* (4th ed.). Wiley. |

---

## Licensing

- **Hardware Designs (`cad/`, `electronics/`)**: Open-source hardware licensed under **CERN-OHL-S v2** (Strongly Reciprocal).
- **Software, Firmware & Tools (`firmware/`, `tools/`)**: Licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE)).

**Mariphony Ecosystem:** [`mariphony-spec`](https://github.com/Mariphony/mariphony-spec) · [`mariphony-physics`](https://github.com/Mariphony/mariphony-physics) · [`mariphony-vault`](https://github.com/Mariphony/mariphony-vault) · [`mariphony-ai`](https://github.com/Mariphony/mariphony-ai) · [`mariphony-twin`](https://github.com/Mariphony/mariphony-twin) · [`mariphony-policy`](https://github.com/Mariphony/mariphony-policy) · [**`mariphony-hw`**](https://github.com/Mariphony/mariphony-hw) · [`mariphony-studio`](https://github.com/Mariphony/mariphony-studio)

# Smart Elevator Destination Dispatch System (SmartDD vs FCFS)

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-127%20passed-success.svg)](https://docs.pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An end-to-end software and hardware solution for optimizing elevator allocation in multi-story buildings. This project implements a **Constrained Multi-Objective Optimization** algorithm (**SmartDD**) to minimize passenger wait times while ensuring fairness (preventing starvation), compared against a standard First-Come-First-Served (**FCFS**) baseline. The system features a custom Discrete-Event Simulation (DES) engine, a custom 3D Isometric GUI (Elevator Race), a 127-test automated suite, and physical hardware integration on an **ESP32** microcontroller via WiFi/BLE.

> **New to the project? Start here:** View the 3-slide visual overview (no programming background required) at **[`V_F/SmartDD_Presentation.pptx`](V_F/SmartDD_Presentation.pptx)** to see what the system solves, how it works, and what you will find inside each folder.

---

## 🚀 Key Features

- **SmartDD Algorithm:** Evaluates a cost function $J(x) = \alpha \mu_W + \beta \mu_R + \gamma \sigma_D$ to optimize wait times, ride times, and service fairness.
- **3-Tier Graceful Degradation:** Handles extreme rush-hour congestion by intelligently relaxing SLA and direction constraints without violating physical capacity.
- **Discrete-Event Simulation (DES):** Accurate kinematic physics, chronological event priority queues, and stochastic boarding times.
- **3D "Elevator Race" GUI:** A side-by-side visual comparison (FCFS vs. SmartDD) built with `tkinter.Canvas`, featuring smooth interpolated movement, passenger sprites, and live telemetry.
- **ESP32 Hardware Integration:** A Remote Strategy Pattern implementation that offloads the allocation decision to a microcontroller in real-time.

---

## 📂 Project Structure & Architecture

The repository is structured following clean architecture and Separation of Concerns.

### Root Directory

- **`CONTRACT.md`**: The class-agreed shared JSON schema and data contract standardizing communication between simulators, algorithms, and the ESP32.
- **`pytest.ini`**: Configuration for the `pytest` runner (sets `pythonpath` and test discovery).
- **`configs/`**: Contains `example.config.json` (the main input file defining building topology, elevator kinematics, and parameters).
- **`data/`**: Contains `requests.csv` (the time-based passenger request list, acting as input).
- **`output/`**: Stores simulation results, including `simulation_fcfs.csv`, `simulation_smart_dd.csv`, `simulation_esp32.csv`, and `esp32_serial.log`.
- **`V_F/` (Verification & Footage)**: Contains `images/` (`elevator_race_guipng.png`) and `videos/` (`ESP_proof.mp4`, `RSP_screen_record.mp4`).
- **`esp32/`**: Microcontroller C++ code (`smart_dd_esp32.ino`) for deploying the algorithm on hardware.

### 📑 `docs/` (Full Academic & Engineering Documentation)

This folder contains the complete report mapped exactly to the assignment requirements:

- `optimization_problem.md`: Mathematical formulation of the objective function and constraints.
- `high_level_design.md` & `low_level_design.md`: System architecture, Strategy/Facade patterns, and class API.
- `allocation_method.md`: The SmartDD algorithm, 3-Tier relaxation strategy, and formal mathematical proofs.
- `simulation_parameters.md`: Detailed JSON schema and parameter definitions.
- `request_generator.md`: Explanation of the traffic generator (Uniform vs. Rush Hour).
- `simulation_and_gui.md`: The DES engine and the 3D Elevator Race GUI.
- `testing_strategy.md`: The 127-test strategy, coverage, and regression tests.
- `output_format.md`: The structure of the exported CSV logs.
- `ESP32.md`: Hardware deployment details and communication protocol.
- `SRS.md`: Complete IEEE 29148 Software Requirements Specification covering functional, non-functional, ESP32 HIL, and traceability requirements.

### 💻 `src/` (Source Code)

- **`main.py`**: The unified entry point (CLI arguments parsing, GUI launch).
- **`algorithm/`**:
  - `elevator_algorithm.py`: Abstract base class (Strategy Pattern).
  - `fcfs_algorithm.py`: The baseline algorithm.
  - `smart_dd_algorithm.py`: The core multi-objective optimizer.
  - `algorithm_factory.py`: Instantiates algorithms dynamically.
- **`models/`**: Domain entities (`Elevator`, `Building`, `Request`, `Response`, `ElevatorState`) and strict JSON validation.
- **`simulator/`**:
  - `elevator_simulator.py`: The physics engine and event loop (DES).
  - `simulation_facade.py`: The unified API for the GUI and CLI.
  - `benchmark.py`: Runs algorithms side-by-side and formats tables.
- **`generator/`**: The auto-generator for time-based requests (`uniform`, `rush_hour`, `csv` replay).
- **`gui/`**:
  - `app.py`: The 3D Isometric Elevator Race visualization.
  - `timeline_player.py`: Reconstructs continuous elevator states for smooth rendering.
- **`transport/`**:
  - `esp32_algorithm.py`: The Remote Strategy that sends requests to the ESP32 via WiFi/BLE.

### 🧪 `tests/` (Automated Verification)

- **`conftest.py`**: Shared pytest fixtures (single/two elevator configs).
- **`test_smoke.py`**: Basic sanity checks.
- **`algorithms/`**: Deep tests for constraints, edge cases (mixed-direction), and stress tests.
- **`models/`, `generator/`, `simulator/`, `integration/`**: Layer-specific unit and integration tests verifying JSON parsing, determinism, physics continuity, and the full end-to-end pipeline.

---

## ⚙️ Quick Start & Execution

### 1. Prerequisites

Ensure you have **Python 3.10+** installed.

### 2. Install Dependencies

Open your terminal in the project root and run:

```bash
python -m pip install pytest pytest-cov pytest-xdist
```

### 3. Run the Simulator

You can run the system in two modes:

```bash
# Run the simulation, export CSVs, print the benchmark table, and launch the 3D GUI
python src/main.py

# Run a headless CLI benchmark across multiple load levels (20, 50, 100 requests)
python src/main.py --benchmark-all --no-gui
```

### 4. Run Automated Tests

The project includes 127 tests covering algorithms, physics, and integrations:

```bash
# Run all tests with verbose output
python -m pytest tests/ -v

# Run with code coverage report
python -m pytest tests/ --cov=src --cov-report=term-missing
```

---

## 🔌 Hardware Integration (ESP32)

The system supports real-time offloading to an `ESP32-S3` microcontroller.

1. Flash the C++ code from `esp32/smart_dd_esp32.ino` to the board.
2. Ensure the ESP32 and your PC are on the same WiFi network (or paired via BLE).
3. The PC's `transport/esp32_algorithm.py` serializes the `ElevatorState` and `Request` into JSON, sends it to the ESP32, and awaits the `elevator_id` allocation response.
4. Benchmarking the ESP32 remote strategy is identical to running local algorithms (`output/simulation_esp32.csv` and `output/esp32_serial.log` are generated).

### 🎥 Video Demonstrations & Hardware Proof

1. **Physical ESP32-S3 Hardware Proof ([`V_F/videos/ESP_proof.mp4`](V_F/videos/ESP_proof.mp4)):** Live recording of the physical `LILYGO T7 S3` (`ESP32-S3`) microcontroller connected via Wi-Fi hotspot, executing real-time `SmartDD` allocation requests alongside the simulator.

<video src="V_F/videos/ESP_proof.mp4" controls width="100%"></video>

2. **PC Simulator & Serial Telemetry Screen Recording ([`V_F/videos/RSP_screen_record.mp4`](V_F/videos/ESP_screen_record.mp4)):** Full screen capture showing the PyCharm CLI execution, Arduino Serial Monitor microsecond logs (`/allocate`), and the synchronized 3D Elevator Race GUI.

<video src="V_F/videos/RSP_screen_record.mp4" controls width="100%"></video>
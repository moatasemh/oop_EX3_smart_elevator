# Software Requirements Specification (SRS)
## Smart Elevator Destination Dispatch System (`SmartDD` vs. `FCFS`) with `ESP32-S3` Hardware-in-the-Loop Integration

**Document ID:** `OOP3-SRS-2026-v1.0`  
**Project Repository:** `oop3`  
**System Version:** `1.0`  
**Standard Alignment:** ISO/IEC/IEEE 29148 / IEEE 830  

---

## Table of Contents
1. [Introduction](#1-introduction)
2. [Overall Description](#2-overall-description)
3. [System Architecture & Design Constraints](#3-system-architecture--design-constraints)
4. [External Interface Requirements](#4-external-interface-requirements)
5. [Functional Requirements](#5-functional-requirements)
6. [Non-Functional Requirements](#6-non-functional-requirements)
7. [Hardware-in-the-Loop (`ESP32-S3`) Specifications](#7-hardware-in-the-loop-esp32-s3-specifications)
8. [Verification, Validation & Traceability Matrix](#8-verification-validation--traceability-matrix)

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the complete functional, non-functional, mathematical, architectural, interface, and hardware-in-the-loop requirements for the **Smart Elevator Destination Dispatch System (`oop3`)**. It serves as the authoritative engineering baseline for implementation, automated verification (`pytest`), comparative benchmarking, and physical microcontroller deployment.

### 1.2 Scope
The system is an end-to-end discrete-event elevator dispatch simulation and real-time hardware offloading platform. It enables researchers, engineers, and evaluators to:
- Model multi-story buildings (including negative basement levels and upper floors) and heterogeneous elevator banks with realistic kinematics.
- Generate synthetic passenger traffic (`uniform` and `rush_hour`) or replay deterministic workloads from `CSV` files.
- Evaluate and compare the multi-objective **Smart Destination Dispatch (`SmartDD`)** algorithm against a standard **First-Come, First-Served (`FCFS`)** baseline.
- Visualize side-by-side elevator dispatch behavior in an interactive **3D Isometric "Elevator Race" GUI**.
- Offload real-time allocation decisions wirelessly over Wi-Fi (`HTTP/JSON`) to a physical **LILYGO T7 S3 (`ESP32-S3`)** microcontroller executing a pure C implementation of `SmartDD`.

### 1.3 Definitions, Acronyms, and Abbreviations
- **DES:** Discrete-Event Simulation — an event-driven simulation paradigm advancing time chronologically across physical and passenger state transitions.
- **FCFS:** First-Come, First-Served — baseline greedy dispatch strategy assigning incoming requests sequentially without destination-based route optimization.
- **SmartDD:** Smart Destination Dispatch — constrained multi-objective optimization algorithm minimizing passenger wait time, ride time, and service delay dispersion via a 3-tier graceful degradation mechanism.
- **HIL:** Hardware-in-the-Loop — real-time execution architecture where the PC simulator delegates decision-making to an external physical microcontroller (`ESP32-S3`).
- **SLA:** Service Level Agreement — target maximum wait-time threshold (`max_wait_s`) enforced strictly in Tier 1 and relaxed gracefully under congestion in Tier 2.
- **KPI:** Key Performance Indicator — quantitative simulation metrics including mean wait time ($\mu_W$), mean ride time ($\mu_R$), stop count, and fairness dispersion ($\sigma_D$).

### 1.4 References
- `CONTRACT.md` — Shared JSON schema and system data contract.
- `README.md` — Project overview, directory structure, and execution guide.
- `docs/optimization_problem.md` — Mathematical formulation of objective function and constraints.
- `docs/high_level_design.md` & `docs/low_level_design.md` — System architecture and class-level API specifications.
- `docs/allocation_method.md` — `SmartDD` insertion heuristic and 3-tier fallback logic.
- `docs/simulation_parameters.md` — Configuration JSON schema and kinematic parameter definitions.
- `docs/ESP32.md` — Hardware deployment and Wi-Fi HTTP/JSON communication protocol.

---

## 2. Overall Description

### 2.1 Product Perspective
The system follows a decoupled, layered Object-Oriented architecture separating domain modeling (`src/models/`), traffic generation (`src/generator/`), allocation algorithms (`src/algorithm/`), remote hardware transport (`src/transport/`), discrete-event physics simulation (`src/simulator/`), 3D visualization (`src/gui/`), and embedded microcontroller firmware (`esp32/`).

```text
+-----------------------------------------------------------------------+
|                        CLI / Entry Point (src/main.py)                |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|                  SimulationFacade (src/simulator/)                    |
+-------------------+-----------------------------------+---------------+
                    |                                   |
                    v                                   v
+-----------------------------------+   +-------------------------------+
|  RequestProvider (src/generator/) |   | ElevatorSimulator (DES Engine)|
|  - CsvRequestLoader               |   | - Kinematics & Event Loop     |
|  - RequestGenerator               |   | - CSV & KPI Telemetry Logger  |
+-----------------------------------+   +---------------+---------------+
                                                        |
                                        Strategy Pattern (ElevatorAlgorithm)
                                        +---------------+---------------+
                                        |               |               |
                                        v               v               v
                                +---------------+ +-----------+ +---------------+
                                | FcfsAlgorithm | |  SmartDD  | | RemoteEsp32   |
                                |  (Local Py)   | |(Local Py) | | (HTTP/JSON)   |
                                +---------------+ +-----------+ +-------+-------+
                                                                        |
                                                               Wi-Fi (Port 80)
                                                                        v
                                                                +---------------+
                                                                |  ESP32-S3 MCU |
                                                                |  (Pure C)     |
                                                                +---------------+
```

### 2.2 Product Functions
1. **Configuration & Domain Validation:** Parse JSON building/simulation definitions (`configs/example.config.json`) and validate physical, temporal, and capacity invariants.
2. **Workload Provisioning:** Load passenger requests from `data/requests.csv` or synthesize reproducible `uniform` / `rush_hour` traffic profiles.
3. **Discrete-Event Simulation Execution:** Simulate elevator motion, acceleration/deceleration kinematics, door dwell and stochastic passenger boarding/alighting times, and queue execution.
4. **Multi-Objective Dispatch Optimization (`SmartDD`):** Evaluate candidate insertion positions $(i, j)$ across all elevators using a weighted cost function and a 3-tier constraint relaxation hierarchy.
5. **Hardware-in-the-Loop Offloading:** Communicate building initialization, post-stop elevator state updates, and live allocation requests to an `ESP32-S3` microcontroller over HTTP/JSON.
6. **Comparative Benchmarking & Telemetry Export:** Execute multi-algorithm comparisons (`FCFS` vs. `SmartDD` / `ESP32`), format CLI comparison tables, and export event/metric logs to `output/*.csv`.
7. **3D Isometric Visualization:** Render synchronized side-by-side elevator races with continuous state interpolation and interactive timeline controls (`play`, `pause`, `speed`, `seek`).

### 2.3 User Classes and Characteristics
- **Academic Evaluator / Instructor:** Reviews architectural cleanliness, SOLID adherence, mathematical rigor, automated test coverage, and empirical hardware-in-the-loop evidence.
- **Simulation Researcher / Developer:** Configures building topologies, tunes objective weights ($\alpha, \beta, \gamma$), executes multi-load CLI benchmarks (`20`, `50`, `100` requests), and inspects CSV telemetry.
- **Embedded Systems Tester:** Flashes the `.ino` firmware onto the `ESP32-S3` board, monitors microsecond latency logs over USB Serial (`COM9`), and verifies Wi-Fi HIL parity.

### 2.4 Operating Environment
- **Host Operating System:** Windows 10/11, macOS, or Linux capable of running Python 3.10+ (verified on Python 3.13 on Windows).
- **Host Runtime & Libraries:** Python standard library (`tkinter`, `urllib.request`, `json`, `csv`, `heapq`, `dataclasses`) plus `pytest`, `pytest-cov`, and `pytest-xdist`.
- **Target Microcontroller Hardware:** `LILYGO T7 S3` (`ESP32-S3` Dev Module, Dual-Core Xtensa LX7 @ 240 MHz) programmed via Arduino IDE `2.3.11`.
- **Network Environment:** Local 2.4 GHz Wi-Fi network / mobile hotspot (`HTTP/1.1` on TCP port `80`) connecting host PC and `ESP32-S3`.

---

## 3. System Architecture & Design Constraints

### 3.1 Architectural Design Patterns
- **Strategy Pattern (`src/algorithm/elevator_algorithm.py`):** Decouples the `ElevatorSimulator` physics engine from dispatch logic. `FcfsAlgorithm`, `SmartDdAlgorithm`, and `RemoteEsp32Algorithm` implement the same abstract contract.
- **Factory Pattern (`src/algorithm/algorithm_factory.py`, `src/generator/generator_factory.py`):** Centralizes dynamic instantiation of algorithms (`"fcfs"`, `"smart_dd"`, `"esp32"`) and request providers (`"csv"`, `"generator"`).
- **Facade Pattern (`src/simulator/simulation_facade.py`):** Provides a unified high-level interface orchestrating configuration loading, request provisioning, simulation execution, and GUI launching.
- **Domain Primitive & Schema Validation (`src/models/validation.py`):** Enforces fail-fast validation on all external JSON/CSV inputs prior to simulation execution.

### 3.2 Design and Implementation Constraints
- **Zero Simulation Engine Coupling for HIL:** Offloading allocation decisions to the `ESP32-S3` shall require zero modifications to `ElevatorSimulator`, CSV logging, or the 3D GUI.
- **Static Memory Allocation on Microcontroller:** The `ESP32-S3` C firmware shall use fixed-size static buffers (`MAX_ELEVATORS=8`, `MAX_FLOORS=128`, `MAX_QUEUE=48`, `MAX_PASSENGERS=64`, `MAX_HTTP_BODY=8192`) with zero dynamic heap allocation (`malloc`/`new`) during request handling to prevent heap fragmentation.
- **Standard Library HTTP Transport:** `RemoteEsp32Algorithm` shall rely solely on Python's built-in `urllib.request` and `json` modules to avoid external networking dependencies.

---

## 4. External Interface Requirements

### 4.1 Command-Line Interface (`CLI`)
The entry point `src/main.py` shall support the following execution modes:
- `python src/main.py` — Runs the default simulation (`FCFS` vs. `SmartDD`), exports CSV logs to `output/`, prints the formatted benchmark comparison table, and launches the 3D GUI.
- `python src/main.py --benchmark-all --no-gui` — Executes headless comparative benchmarks across standardized load tiers (`20`, `50`, and `100` passenger requests).
- `python src/main.py --esp32-url http://<ESP32_IP>` — Runs a comparative simulation (`fcfs` vs. live `esp32` microcontroller), exporting `output/simulation_fcfs.csv` and `output/simulation_esp32.csv`.

### 4.2 File Interfaces (Input & Output)
- **Building & Simulation Configuration (`configs/example.config.json`):** JSON file defining floor range (`min_floor`, `max_floor`), elevator list (IDs, capacities, max weights, speeds, acceleration, door times), boarding time parameters, and `SmartDD` objective weights ($\alpha, \beta, \gamma$) and `max_wait_s`.
- **Passenger Requests Input (`data/requests.csv`):** CSV file containing chronological passenger arrivals (`request_id`, `time_s`, `src_floor`, `dst_floor`, `weight_kg`).
- **Simulation Telemetry Outputs (`output/*.csv`):** Exported CSV files (`simulation_fcfs.csv`, `simulation_smart_dd.csv`, `simulation_esp32.csv`) recording per-request assignment, pickup time, dropoff time, wait duration, ride duration, and aggregate KPIs.
- **Hardware Serial Log (`output/esp32_serial.log`):** Plain-text telemetry log captured from the `ESP32-S3` USB Serial interface documenting boot status, Wi-Fi IP address, `/init` confirmation, and per-request `/allocate` decisions with active tier and microsecond execution times.

### 4.3 Hardware Communication Interface (`Wi-Fi HTTP/JSON`)
Communication between `RemoteEsp32Algorithm` (Host PC) and `ESP32-S3` (Target MCU) shall conform to the following REST/JSON contract over TCP port `80`:

| Endpoint | HTTP Method | Direction | Request / Response Contract |
| :--- | :--- | :--- | :--- |
| `/health` | `GET` | PC $\to$ ESP32 | Verifies device reachability. Returns `{"status":"ok","chip":"ESP32-S3","algorithm":"SmartDD-C"}`. |
| `/init` | `POST` | PC $\to$ ESP32 | Transmits building floor bounds, elevator physical specs, kinematics, and `SmartDD` parameters ($\alpha, \beta, \gamma, \text{max\_wait\_s}$). |
| `/state` | `POST` | PC $\to$ ESP32 | Synchronizes each elevator's `time_s`, `floor`, `queue`, `persons`, `load_kg`, and `boarded_request_ids` after simulation stop events. |
| `/allocate` | `POST` | PC $\leftrightarrow$ ESP32 | Sends `request_id`, `time_s`, `src`, `dst`, `weight_kg`; returns selected `elevator_id`, updated `queue`, `tier` (`1`, `2`, or `3`), and on-chip `compute_us`. |

---

## 5. Functional Requirements

### 5.1 Domain Modeling & Validation (`src/models/`)
- **FR-01 (Building Topology):** The system shall model buildings supporting arbitrary contiguous integer floor ranges `[min_floor, max_floor]`, including negative basement levels (e.g., `-2`, `-1`, `0` through `20`).
- **FR-02 (Elevator Physical State):** Each `Elevator` entity shall track its current floor, continuous vertical position, velocity/direction state (`IDLE`, `MOVING_UP`, `MOVING_DOWN`, `BOARDING`), ordered stop queue, onboard passenger count, current payload weight (`kg`), and boarded request IDs.
- **FR-03 (Input Validation):** `validation.py` shall reject invalid configurations—including `min_floor >= max_floor`, non-positive capacities/weights/speeds, `src == dst` requests, or out-of-bounds floors—by raising descriptive exceptions before simulation starts.

### 5.2 Workload Generation & Loading (`src/generator/`)
- **FR-04 (CSV Request Replay):** `CsvRequestLoader` shall parse external CSV request files, validate column types and floor bounds, and return chronologically ordered `Request` objects.
- **FR-05 (Synthetic Traffic Generation):** `RequestGenerator` shall generate deterministic, seed-controlled passenger workloads supporting both `uniform` inter-arrival distributions and `rush_hour` directional traffic spikes (e.g., morning up-peak from lobby `0` and evening down-peak to lobby `0`).

### 5.3 Discrete-Event Simulation Engine (`src/simulator/`)
- **FR-06 (Chronological Event Loop):** `ElevatorSimulator` shall advance simulation time using a chronological event queue handling `REQUEST_ARRIVAL`, `ELEVATOR_ARRIVAL`, and `DOOR_CLOSE` / boarding completion events without fixed-step polling drift.
- **FR-07 (Kinematic Motion Physics):** The simulator shall compute inter-floor travel durations accounting for elevator maximum velocity, acceleration/deceleration profiles, and floor height.
- **FR-08 (Stop & Boarding Dynamics):** Upon arriving at a scheduled stop, the simulator shall alight passengers whose destination matches the current floor, board waiting passengers assigned to that elevator within capacity/weight limits, and compute dwell time using `BoardingTimeConfig`.
- **FR-09 (KPI Aggregation):** Upon simulation completion, the engine shall compute total simulation duration, average wait time ($\mu_W$), maximum wait time, average ride time ($\mu_R$), wait-time standard deviation ($\sigma_D$), and total elevator stops.

### 5.4 Dispatch Algorithms (`src/algorithm/`)
- **FR-10 (`FCFS` Baseline):** `FcfsAlgorithm` shall assign each incoming request to the earliest-available or lowest-queue-depth elevator following first-come, first-served ordering without mid-route reordering.
- **FR-11 (`SmartDD` Multi-Objective Optimization):** `SmartDdAlgorithm` shall evaluate all valid pickup insertion index pairs $(i, j)$ ($0 \le i \le j \le |Q|$) across all elevators in the bank and select the assignment minimizing the incremental cost objective:
  $$J(x) = \alpha \mu_W + \beta \mu_R + \gamma \sigma_D$$
  where $\alpha, \beta, \gamma \ge 0$ weight wait time, ride time, and fairness dispersion respectively.
- **FR-12 (Hard Physical Invariants):** Across all tiers, `SmartDD` shall never allow an elevator's projected passenger count to exceed `max_persons` or its projected cabin mass to exceed `max_weight_kg` at any point along its planned route.
- **FR-13 (3-Tier Graceful Degradation):**
  - **Tier 1 (Strict SLA & Direction):** Candidate insertion must preserve committed travel direction consistency and ensure projected wait times remain within `max_wait_s`.
  - **Tier 2 (SLA Relaxation):** If no Tier 1 insertion exists across the bank, the algorithm relaxes `max_wait_s` while preserving direction consistency and hard capacity/weight limits.
  - **Tier 3 (Guaranteed Service Fallback):** If no Tier 2 insertion exists, the algorithm evaluates unconstrained insertion positions (still strictly enforcing `max_persons` and `max_weight_kg`) to guarantee zero request starvation.

### 5.5 3D Isometric GUI & Benchmarking (`src/gui/`, `src/simulator/benchmark.py`)
- **FR-14 (Side-by-Side 3D Elevator Race):** `src/gui/app.py` shall render two synchronized isometric building shafts comparing `FCFS` and `SmartDD` concurrently on a `tkinter.Canvas`, displaying elevator cabins, floor indicators, passenger counts, and live KPI telemetry.
- **FR-15 (Interactive Timeline Playback):** `TimelinePlayer` (`src/gui/timeline_player.py`) shall reconstruct continuous elevator positions and passenger states at arbitrary timestamps $t$, supporting Play, Pause, playback speed multipliers, and timeline scrubbing.
- **FR-16 (Comparative Benchmark Reporting):** `BenchmarkRunner.format_comparison_table()` shall generate formatted side-by-side tabular summaries comparing `FCFS` and `SmartDD` (or `ESP32`) metrics across single or multi-load runs.

---

## 6. Non-Functional Requirements

- **NFR-01 (Algorithmic Parity):** For identical configurations and request streams, the C implementation of `SmartDD` running on the `ESP32-S3` shall produce identical routing decisions and simulation KPIs (`output/simulation_esp32.csv`) as the Python reference implementation (`output/simulation_smart_dd.csv`).
- **NFR-02 (Real-Time Embedded Latency):** On-chip `SmartDD` evaluation on the 240 MHz `ESP32-S3` shall complete within `< 150 ms` (`150,000 µs`) per request under peak rush-hour queue depth (empirically verified at `0.20 ms – 97.98 ms` across `R1–R50`).
- **NFR-03 (Determinism & Reproducibility):** Given identical `SimulationConfig` and seed parameters, `RequestGenerator` and `ElevatorSimulator` shall produce bit-identical event sequences and CSV outputs across repeated runs.
- **NFR-04 (Modularity & Testability):** Business logic in `models/`, `algorithm/`, `generator/`, and `simulator/` shall maintain zero dependencies on `tkinter` or physical serial/Wi-Fi hardware so all 127 automated tests execute headlessly in CI/CLI environments.
- **NFR-05 (Security & Credential Hygiene):** Source files committed to version control (`esp32/`) shall store placeholder credentials (`"YOUR_WIFI_SSID"`, `"YOUR_WIFI_PASSWORD"`) rather than personal network secrets.

---

## 7. Hardware-in-the-Loop (`ESP32-S3`) Specifications

### 7.1 Target Hardware & Firmware Footprint
- **Microcontroller Board:** `LILYGO T7 S3` (`ESP32-S3` Dev Module, Dual-Core Xtensa LX7 @ 240 MHz, USB CDC Serial on `COM9`).
- **Compiled Binary Footprint:** `1,002,652 bytes` flash storage (`76%` of `1,310,720 bytes` partition) and `95,904 bytes` global variables (`29%` of `327,680 bytes` dynamic SRAM, leaving `231,776 bytes` for stack/local variables).

### 7.2 Empirical HIL Verification Telemetry
During the 50-request benchmark (`R1–R50`, 2 elevators `E1` and `E2`, floors `-2` to `20`, host `http://172.20.10.5`), the `ESP32-S3` controller achieved the following verified execution profile:
- **Light Load (`R1`):** `E1 (Tier 1, 200 us)` (`0.20 ms`).
- **Moderate Load (`R45`, `R46`, `R48`):** `E2 (Tier 1, 31,087 – 38,919 us)` (`31.1 – 38.9 ms`).
- **Peak Congestion (`R43`, `R44`, `R47`, `R49`, `R50`):** `E1 (Tier 2, 57,511 – 97,979 us)` (`57.5 – 98.0 ms`), confirming automatic engagement of Tier 2 SLA relaxation under peak queue saturation while keeping `E2` in Tier 1.

---

## 8. Verification, Validation & Traceability Matrix

### 8.1 Automated Test Suite (`tests/`)
Quality assurance is enforced via an automated `pytest` suite comprising **127 passing tests** organized across seven verification layers:
- `tests/test_smoke.py` — End-to-end sanity checks verifying module imports and baseline simulation startup.
- `tests/models/` (`test_validation.py`, `test_simulation_config.py`, `test_request_model.py`, `test_elevator_model.py`, `test_building_model.py`) — Boundary condition and invariant tests.
- `tests/algorithms/` (`test_factory.py`, `test_fcfs_algorithm.py`, `test_smart_dd_core.py`, `test_smart_dd_constraints.py`, `test_smart_dd_edge_cases.py`, `test_smart_dd_stress.py`) — Optimality, mixed-direction edge cases, capacity/weight enforcement, tier fallback, and stress verification.
- `tests/generator/` (`test_csv_request_loader.py`, `test_request_generator.py`) — CSV parsing error handling and stochastic distribution reproducibility.
- `tests/simulator/` (`test_elevator_simulator_physics.py`, `test_elevator_simulator_events.py`, `test_elevator_simulator_metrics.py`) — Kinematic equations, chronological event ordering, and KPI accuracy.
- `tests/gui/` (`test_timeline_player.py`) — Continuous state interpolation and playback controls.
- `tests/integration/` (`test_end_to_end.py`, `test_simulation_facade.py`, `test_benchmark.py`) — Full pipeline execution and multi-algorithm comparison tables.

### 8.2 Requirements Traceability Matrix (RTM)

| Req ID | Requirement Summary | Implementing Module(s) | Verification Artifact / Test |
| :--- | :--- | :--- | :--- |
| `FR-01..03` | Building, Elevator, Request models & validation | `src/models/*.py` | `tests/models/test_*.py` |
| `FR-04..05` | CSV request loading & traffic generation | `src/generator/*.py` | `tests/generator/test_*.py` |
| `FR-06..09` | DES event loop, kinematics, boarding & KPIs | `src/simulator/elevator_simulator.py` | `tests/simulator/test_*.py` |
| `FR-10` | `FCFS` baseline allocation | `src/algorithm/fcfs_algorithm.py` | `tests/algorithms/test_fcfs_algorithm.py` |
| `FR-11..13` | `SmartDD` cost optimization & 3-Tier fallback | `src/algorithm/smart_dd_algorithm.py` | `tests/algorithms/test_smart_dd_*.py` |
| `FR-14..15` | 3D Isometric GUI & Timeline Player | `src/gui/app.py`, `timeline_player.py` | `tests/gui/test_timeline_player.py`, `V_F/images/elevator_race_guipng.png` |
| `FR-16` | Comparative Benchmark Runner & CSV export | `src/simulator/benchmark.py`, `main.py` | `tests/integration/test_benchmark.py`, `output/simulation_*.csv` |
| `NFR-01..02` | `ESP32-S3` HIL parity & `<150 ms` latency | `src/transport/esp32_algorithm.py`, `esp32/` | `output/esp32_serial.log`, `V_F/videos/ESP_proof.mp4` |
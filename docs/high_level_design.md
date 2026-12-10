# 3. High-Level Design & Architecture

## 3.1 Architectural Goal
The system must fulfill two distinct operational modes using the exact same allocation logic:
1. **Simulation Mode:** A full discrete-event simulation running on a PC to benchmark algorithms and visualize the building.
2. **Hardware Mode:** Offloading the allocation decision to an ESP32 microcontroller via BLE/WiFi.

To achieve this without code duplication, the architecture relies on **decoupling the allocation algorithm from the execution environment**. 

## 3.2 Key Design Patterns
- **Strategy Pattern:** Both FCFS and SmartDD implement a common `ElevatorAlgorithm` interface. The system can swap the algorithm dynamically.
- **Facade Pattern:** The `SimulationFacade` provides a unified API for the GUI, CLI, and benchmark runners, hiding the complexity of request generation, simulation, and CSV exporting.
- **Factory Pattern:** `AlgorithmFactory` and `GeneratorFactory` instantiate the correct strategies based on user configuration.

## 3.3 Main Software Components

```text
+-----------------------------------------------------------------------------------+
|                                 PC (Simulation)                                   |
|                                                                                   |
|  +-------------+     +-------------------+     +-------------------------------+  |
|  | GUI / CLI   | --> | SimulationFacade  | --> | Discrete-Event Simulator      |  |
|  +-------------+     +-------------------+     | (Event Loop, Physics, Metrics)|  |
|                              |                +-------------------------------+   |
|                              v                               |                    |
|                      +----------------+                      v                    |
|                      | AlgorithmFactory|             +------------------+          |
|                      +----------------+              | ElevatorState    |          |
|                              |                       | (Telemetry)      |          |
|                              v                       +------------------+          |
|               +-----------------------------+                 |                    |
|               |     ElevatorAlgorithm       | <---------------+                    |
|               |     (Abstract Strategy)     |                                      |
|               +-----------------------------+                                      |
|                     ^               ^                                              |
|         +-----------+               +-----------+                                  |
|         |                                       |                                  |
| +----------------+                     +--------------------+                      |
| | FCFSAlgorithm  |                     | SmartDDAlgorithm   |                      |
| +----------------+                     +--------------------+                      |
+-----------------------------------------------------------------------------------+
                                                ^
                                                | Implements the same interface
                                                |
+-----------------------------------------------------------------------------------+
|                                 ESP32 (Hardware)                                  |
|                                                                                   |
| +--------------------+    (JSON/BLE)    +---------------------------------------+ |
| | RemoteEsp32Strategy| <==============> | ESP32 Firmware (C / MicroPython)    | |
| | (PC Transport Layer|                   |  - Receives {src, dst, state}         | |
| |  acts as an Alg.)  |                   |  - Runs SmartDD logic                 | |
| +--------------------+                   |  - Returns {elevator_id}              | |
|                                          +---------------------------------------+ |
+-----------------------------------------------------------------------------------+
# 4. Low-Level Design & Class Abstraction

## 4.1 Architectural Overview
The low-level design follows a strict separation of concerns. 
- **Models** represent the data and business rules (immutable configuration and mutable state).
- **Algorithms** implement the `Strategy` pattern, allowing interchangeable allocation logic.
- **Simulator** handles the physics, time, and event loop, acting as a `Context` for the algorithms.
- **Generators** handle the creation of input data.

## 4.2 Main Classes & Public API

### 4.2.1 Domain Models

#### Class: `Elevator`
**Description:** Represents the physical and kinematic constraints of a single elevator. Immutable configuration.
**Public Methods / Attributes:**
- `elevator_id: str`: Unique identifier (e.g., "E1").
- `floors: set[int]`: Set of floors this elevator can serve.
- `max_weight_kg: float`: Maximum physical load.
- `max_persons: int`: Maximum passenger capacity.
- `max_speed_floors_per_s: float`, `acceleration_floors_per_s2: float`: Kinematic limits.
- `check_floor(src: int, dst: int) -> bool`: Returns `True` if the elevator serves both floors.

#### Class: `Request`
**Description:** Represents a single passenger call.
**Public Methods / Attributes:**
- `request_id: str`: Unique ID (e.g., "R1").
- `time_s: float`: The timestamp the request was made.
- `src: int`, `dst: int`: Origin and destination floors.
- `from_dict(data: dict) -> Request`: Static factory method with full validation.

#### Class: `ElevatorState`
**Description:** A mutable telemetry snapshot reported by the simulator or the ESP32 hardware.
**Public Methods / Attributes:**
- `elevator_id: str`, `time_s: float`, `floor: int`: Current physical position.
- `queue: list[int]`: The current planned stop sequence.
- `persons: int`, `load_kg: float`: Current occupancy.
- `boarded_request_ids: list[str]`: Passengers who successfully boarded at the last stop.

#### Class: `SimulationConfig`
**Description:** The global configuration loaded from JSON.
**Public Methods / Attributes:**
- `seed: int`: For deterministic randomness.
- `building: Building`: The building aggregate (contains elevators).
- `from_json(filepath: str) -> SimulationConfig`: Static factory method.

---

### 4.2.2 The Algorithm Layer (Strategy Pattern)

#### Abstract Class: `ElevatorAlgorithm`
**Description:** The core interface. Both local algorithms and the remote ESP32 handler must implement this.
**Public Methods:**
- `allocate(request: Request) -> Response`: The main decision method. Takes a request and returns the assigned elevator ID.
- `update_state(state: ElevatorState) -> None`: Synchronizes the algorithm's internal view with physical reality.
- `get_eligible_elevators(request: Request) -> list[Elevator]`: Helper to filter out elevators that don't serve the route.

#### Concrete Class: `SmartDDAlgorithm` (Inherits `ElevatorAlgorithm`)
**Description:** The multi-objective destination dispatch algorithm.
**Public Methods:**
- `__init__(config: SimulationConfig, alpha: float = 2.0, beta: float = 1.0, gamma: float = 1.0, max_wait_s: float = 120.0)`: Initializes weights and strict SLA bounds.
- `allocate(request: Request) -> Response`: Overrides the base method to perform the exhaustive \((e, i, j)\) search.
- `update_state(state: ElevatorState) -> None`: Overrides to transition waiting passengers to onboard based on `boarded_request_ids`.

---

### 4.2.3 The Simulation Engine

#### Class: `ElevatorSimulator`
**Description:** The Discrete-Event Simulation (DES) engine.
**Public Methods:**
- `__init__(config: SimulationConfig, algorithm: ElevatorAlgorithm)`: Binds the building data and the chosen strategy.
- `run(requests: list[Request]) -> SimulationResult`: Executes the simulation loop until all requests and elevator movements are resolved.
- *(Private)* `_handle_request(request, now_s)`: Calls `algorithm.allocate()` and updates internal physics queues.
- *(Private)* `_handle_arrival(elevator_id, action_id, now_s)`: Handles the physics of arriving at a floor, boarding, and alighting.

#### Class: `SimulationFacade`
**Description:** Hides the complexity of the simulator from the GUI and CLI.
**Public Methods:**
- `__init__(config_path: str | Path)`: Loads and validates the JSON config.
- `generate_requests(source_type: str, **kwargs) -> list[Request]`: Wraps the Request Generator.
- `run_single(algorithm_name: str, requests: list[Request], export_csv_path: str = None) -> SimulationResult`: Runs one algorithm.
- `run_benchmark(algorithm_names: list[str], requests: list[Request], output_dir: str = None) -> tuple[dict, str]`: Runs multiple algorithms and formats a comparison table.

---

### 4.2.4 Data Transfer Objects (DTOs)

#### Class: `Response`
**Description:** The output of the allocation logic.
**Public Methods / Attributes:**
- `request_id: str`: Matches the incoming request.
- `elevator_id: str`: The assigned elevator.
- `to_dict() -> dict`: Serializes to JSON (crucial for ESP32 communication).

#### Class: `SimulationResult`
**Description:** The final output of a simulation run.
**Public Methods / Attributes:**
- `building_name: str`, `algorithm_name: str`.
- `metrics: SimulationMetrics`: (Contains avg_wait, max_wait, std_dev, etc.).
- `passenger_metrics: list[PassengerMetrics]`: Granular data for every passenger.
- `event_log: list[SimulationLogEntry]`: Chronological log of ALLOCATION and STOP events.
- `to_csv(output_path: Path) -> Path`: Exports the `event_log` to the required CSV format (Assignment Requirement #10).

---

## 4.3 ESP32 Abstraction Mapping (C / C++)
When translating this design to the ESP32 (ESP-IDF/C), the abstractions map as follows:
- `SimulationConfig` and `Building` -> **Compile-time constants** (or stored in NVS Flash).
- `Elevator` and `Request` -> **C Structs** (e.g., `typedef struct { int src; int dst; } Request;`).
- `ElevatorState` -> **C Struct** passed by reference (to avoid memory allocations).
- `SmartDDAlgorithm` -> A **pure C module** with a function signature like `Response calculate_allocation(const Request* req, const ElevatorState* states, int num_elevators);`.
- `ElevatorAlgorithm` (Interface) -> An **abstract C interface** implemented by the Wi-Fi/BLE transport layer (`RemoteEsp32Strategy`).
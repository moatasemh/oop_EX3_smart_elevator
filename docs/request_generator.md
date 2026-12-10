# 7. Time-Based Request Generation

To evaluate the allocation algorithms under various realistic conditions, the system requires a dynamic stream of time-based passenger requests. The request generator is completely decoupled from the simulator and uses the validated `SimulationConfig` JSON as its sole configuration input.

## 7.1 Request Data Structure (`Request`)
A single passenger request follows the class-agreed contract (`CONTRACT.md`). It represents a passenger arriving at an origin floor at a specific simulation timestamp with a desired destination floor.

| Field | Type | Description |
| :--- | :--- | :--- |
| `request_id` | `string` | Unique sequential identifier for the request (e.g., `"R1"`). |
| `time_s` | `float` | The simulation timestamp ($\ge 0.0$) at which the passenger presses the destination button. |
| `src` | `int` | The origin floor where the passenger is waiting (`src` $\in$ `building.floors`). |
| `dst` | `int` | The destination floor (`dst` $\in$ `building.floors`, `dst != src`). |

## 7.2 Request Stream Format (`requests.csv`)
The generated requests can be exported to CSV format, serving as a reproducible input stream for any simulator or hardware controller:
- **Header:** `request_id,time_s,src,dst`
- **Sorting:** Strictly sorted by `time_s` (ascending). If two requests occur at the exact same timestamp, ties are broken lexicographically by `request_id` to maintain deterministic ordering.

```csv
request_id,time_s,src,dst
R1,3.10,0,7
R2,9.85,0,12
R3,10.20,5,0
```

## 7.3 Auto-Generator Architecture (`GeneratorFactory`)
The auto-generator (`src/generator/`) uses the **Factory Pattern** (`GeneratorFactory.create(...)`) to instantiate request providers from the `SimulationConfig` JSON:

### A. Valid Origin–Destination (O–D) Filtering
Before generating any requests, the generator inspects `config.building.floors` and `config.building.elevators` to build the pool of physically routable `(src, dst)` pairs. It strictly enforces `src != dst` and guarantees that **at least one elevator** in the building serves both `src` and `dst`, preventing unroutable requests.

### B. Supported Traffic Patterns
1. **`uniform` Pattern:** Requests arrive uniformly throughout `duration_s`, with `(src, dst)` pairs sampled uniformly from the valid O–D pool. Represents steady-state, off-peak traffic.
2. **`rush_hour` Pattern:** Simulates morning up-peak and evening down-peak congestion. Reads `lobby_floor` (defaulting to `0`) from `building.metadata` and biases a high proportion of trips to originate from or terminate at the lobby, creating directional stress tests for the allocation algorithm.
3. **`csv` Replay Provider:** Loads an existing `requests.csv` file and validates every request against `config.building`.

### C. Deterministic Randomness
All generators use an isolated PRNG seeded with `config.seed` (`random.Random(config.seed)`). Running the generator twice with the same JSON configuration produces the exact same sequence of `Request` objects, ensuring a fair, identical workload when benchmarking `FCFS` against `SmartDD`.

## 7.4 Example Usage
`SimulationFacade` delegates request creation to `GeneratorFactory` and returns a time-sorted `list[Request]` ready for `ElevatorSimulator`:

```python
from simulator.simulation_facade import SimulationFacade

facade = SimulationFacade("configs/example.config.json")
requests = facade.generate_requests(
    source_type="rush_hour",
    num_requests=40,
    duration_s=180.0,
)
```
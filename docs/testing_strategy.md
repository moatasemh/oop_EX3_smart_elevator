# 9. Testing Strategy

To guarantee mathematical correctness, physical safety invariants, and deterministic reproducibility across refactors, the system is verified by a multi-layered automated **`pytest`** suite (`src/tests/`) comprising **126 automated tests** across **21 test modules** and shared fixture infrastructure (`conftest.py`).

## 9.1 Testing Philosophy & Tooling
- **Test Pyramid:** Structured across four progressive layers:
  1. *Smoke & Sanity Tests* (`test_smoke.py`) — verifies module imports, fixture wiring, and baseline allocation paths.
  2. *Unit & Domain Invariant Tests* — validates JSON parsing, strict schema rules, and kinematic equations.
  3. *Algorithmic & Stress Tests* — exercises `FCFS` and `SmartDD` under normal, edge-case, and high-congestion loads.
  4. *System & End-to-End Integration Tests* — validates the full pipeline (`JSON → Requests → DES Simulator → CSV Output → 3D Timeline`).
- **Deterministic & Isolated Execution:** Every test is stateless and independent. Reusable building topologies (`example_config`, `single_elevator_config`, `two_elevator_config`) and request factories (`make_request`) are injected via `src/tests/conftest.py`, ensuring order-independent execution.
- **Tooling:** Executed with `pytest` (with optional line-level coverage analysis via `pytest-cov`).

## 9.2 Test Suite Architecture (`src/tests/`)
The test suite is organized by architectural layer:
- **Models & Schema Validation (`test_validation.py`, `test_elevator_model.py`, `test_building_model.py`, `test_request_model.py`, `test_simulation_config.py`):** Verifies strict JSON key enforcement, floor range/list parsing, rejection of Python `bool` values masquerading as `int`, unique elevator IDs, and route eligibility (`src != dst`).
- **Workload Generation & CSV Parsing (`test_request_generator.py`, `test_csv_request_loader.py`):** Validates `seed`-based determinism, chronological sorting `(time_s, request_id)`, `rush_hour` lobby-bias statistics vs. `uniform` traffic, and CSV round-trip serialization.
- **Allocation Algorithms (`test_factory.py`, `test_fcfs_algorithm.py`, `test_smart_dd_core.py`, `test_smart_dd_constraints.py`, `test_smart_dd_edge_cases.py`, `test_smart_dd_stress.py`):** Exhaustively tests strategy instantiation, FIFO baseline behavior, and `SmartDD` optimization invariants.
- **Discrete-Event Simulator & Physics (`test_elevator_simulator_physics.py`, `test_elevator_simulator_events.py`, `test_elevator_simulator_metrics.py`):** Validates trapezoidal/triangular kinematic travel times, event heap ordering, passenger lifecycle timestamps, and KPI aggregation.
- **Orchestration, Benchmarking & End-to-End (`test_simulation_facade.py`, `test_benchmark.py`, `test_end_to_end.py`):** Verifies state isolation between competing algorithms, comparison table formatting, and full CSV generation.
- **GUI Timeline Reconstruction (`test_timeline_player.py`):** Headless verification of continuous fractional cabin interpolation and completion counts at $t = 0$, mid-flight, and $t = T_{\text{end}}$ without spawning a Tkinter window.

## 9.3 Algorithm-Specific Verification (`SmartDD`)
Because `SmartDDAlgorithm` performs constrained multi-objective optimization with 3-Tier graceful degradation, dedicated test suites target its mathematical and operational guarantees:
1. **Core Optimization & Tie-Breaking (`test_smart_dd_core.py`, `test_smart_dd_constraints.py`):**
   - Verifies en-route pickup/dropoff insertion (`[1, 10]` + `3 → 7` $\implies$ `[1, 3, 7, 10]`), consecutive stop deduplication, and deterministic lexicographic tie-breaking `(J(x), len(queue), elevator_id, i, j)` to eliminate redundant return trips.
2. **Physical & Direction Constraints (`test_smart_dd_constraints.py`, `test_smart_dd_stress.py`):**
   - *Capacity Invariance:* Runs 30+ sequential allocations under tight `max_persons` and `max_weight_kg` limits, asserting that physical capacity is never exceeded and infeasible requests raise `RuntimeError`.
   - *Direction Profile:* Unit-tests `_direction_profile` across monotonic climbs, descents, and direction reversals to prevent U-turns while passengers are onboard.
3. **Regression & Hardware Edge Cases (`test_smart_dd_edge_cases.py`):**
   - *Second-Occurrence Pickup:* Reproduces congestion at a floor where the cabin fills up on the first stop and verifies that subsequent waiting passengers are scheduled on a later visit rather than rejected.
   - *ESP32 Telemetry Fallback:* Tests `update_state()` when `boarded_request_ids` is omitted (`None`), verifying that the fallback pickup heuristic accurately tracks onboard passengers for embedded controllers.

## 9.4 Simulator & Physics Verification
- **Kinematic Continuity (`test_elevator_simulator_physics.py`):** Verifies $\tau_e(0) = 0$, up/down symmetry, trapezoidal and triangular regimes, and $C^1$ continuity at the ramp threshold $\Delta f = v_{\max}^2 / a$.
- **Event & Lifecycle Integrity (`test_elevator_simulator_events.py`, `test_elevator_simulator_metrics.py`):** Confirms out-of-order input requests are processed chronologically, `PICKUP` strictly precedes `DROPOFF`, `avg_total_time_s == avg_wait_time_s + avg_ride_time_s`, and $\sigma_D = 0$ on single-passenger runs.

## 9.5 Execution & Coverage Commands
```bash
# Run the full 126-test suite from src/
python -m pytest tests/ -v

# Run with line-by-line code coverage report
python -m pytest tests/ --cov=. --cov-report=term-missing
```
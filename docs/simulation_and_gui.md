# 8. Complete Simulation & Graphical User Interface (GUI)

## 8.1 The Simulation Engine (`ElevatorSimulator`)
To evaluate and compare allocation strategies under realistic physical dynamics, we implemented a custom **Discrete-Event Simulation (DES)** engine (`src/simulator/elevator_simulator.py`). The simulator is completely decoupled from the allocation logic and communicates exclusively through the abstract `ElevatorAlgorithm` interface (`allocate()` and `update_state()`).

### Core Physics & Event Loop
- **Chronological Event Priority Queue:** Driven by a min-heap (`heapq`) that jumps directly between discrete physical events:
  - `REQUEST` (`_EVT_REQUEST`): A passenger registers a call at `time_s`. In-transit cabin positions are synchronized, `algorithm.allocate(request)` assigns an elevator, and if `SmartDD` inserts a closer en-route stop ahead of an active target, the cabin updates its trajectory smoothly.
  - `ARRIVAL` (`_EVT_ARRIVAL`): An elevator completes its travel segment and arrives at its target floor. Arriving passengers alight, waiting passengers board within `max_persons` and `max_weight_kg` limits, and a stochastic boarding/alighting duration is sampled from `boarding_time_s` using `config.seed`.
  - `DOOR_READY` (`_EVT_DOOR_READY`): Door opening, passenger transfer, and door closing complete, dispatching the cabin toward the next stop in its queue.
- **Exact Kinematics:** Inter-floor travel times are computed using the continuous Trapezoidal/Triangular velocity profile (Theorem 1), incorporating `max_speed_floors_per_s`, `acceleration_floors_per_s2`, `door_open_s`, and `door_close_s`.
- **Passenger Lifecycle Tracking:** Records exact timestamps for `ASSIGN` (request arrival/allocation), `PICKUP` (cabin boarding), and `DROPOFF` (destination arrival) for every individual passenger.

### Measuring Optimization & Fairness
The simulator aggregates per-passenger and fleet-wide telemetry into `SimulationMetrics`:
- **Average & Maximum Wait Time ($\mu_W, \max W_k$):** Measures responsiveness and verifies bounded starvation.
- **Average Ride & Total Service Time ($\mu_R, \mu_D$):** Captures end-to-end passenger experience.
- **Standard Deviation of Total Time ($\sigma_D$):** Quantifies service fairness across passengers.
- **Total Stops & Floors Traveled:** Measures mechanical wear and energy efficiency.

## 8.2 The Graphical User Interface (GUI) — "3D Elevator Race"
To satisfy the requirement for an output allocation GUI, we built a **3D Isometric Visualization** (`src/gui/app.py`) using Python's native `tkinter.Canvas`. Instead of a static table, the GUI runs a synchronized side-by-side visual race comparing `FCFS` (left building) against `SmartDD` (right building) on the exact same building and passenger workload.

### Visual Features
- **Side-by-Side 3D Isometric Buildings:** Renders floor slabs, right-hand floor badges, and translucent glass elevator shafts with depth perspective.
- **Smoothly Interpolated Cabins:** Elevator cabins glide continuously between floors using kinematic interpolation rather than jumping between integer floor indices.
- **Passenger Sprites with Destination Badges:** Waiting passengers stand on floor slabs and onboard passengers ride inside the glass cabins, each displaying a floating badge with their target floor number—making en-route grouping in `SmartDD` immediately visible compared to redundant round-trips in `FCFS`.
- **Elevator Race HUD:** A heads-up summary card in the bottom-right corner displays:
  - Live completion progress bars (e.g., `25/40`).
  - Live and final Average Wait Time (`AvgWait`).
  - Overall efficiency advantage on Ariel Tower: *"SmartDD Saves: -56% Passenger Wait • -31 Stops • -454 Floors"*.

### Interactive Controls
- **Play / Pause / Restart:** Full control over simulation playback.
- **Speed Multiplier (`1x`, `2x`, `5x`):** Accelerates playback to inspect both immediate routing decisions and long-term congestion behavior.
- **Interactive Timeline Scrubber:** A seek-bar allowing the user to scrub forward or backward to any timestamp $t \in [0, T_{\text{end}}]$.

## 8.3 Architecture & Single-Click Execution
The GUI delegates state reconstruction to `SimulationTimeline` (`src/gui/timeline_player.py`), which pre-processes `SimulationResult` into continuous fractional cabin positions and passenger states. This decouples rendering from physics calculations and guarantees smooth ~30 FPS playback regardless of simulation duration.

`src/main.py` serves as the unified entry point via `SimulationFacade`, supporting both full 3D visualization and headless CLI benchmarking:

```bash
# 1. Run the simulation, export CSV logs, print benchmark table, and open the 3D GUI
python main.py

# 2. Run in headless CLI-only mode (without opening the GUI window)
python main.py --no-gui
```
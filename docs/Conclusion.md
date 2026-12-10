## 12. Conclusion & Summary of Results

### 12.1 Assignment Conclusion

This project delivered a complete, end-to-end software and hardware engineering solution for multi-story elevator dispatching (`oop3`), bridging formal mathematical optimization, Object-Oriented software architecture, Discrete-Event Simulation (DES), interactive 3D visualization, and real-time embedded systems integration.

By adhering strictly to SOLID principles and decoupled design patterns—specifically the **Strategy** (`ElevatorAlgorithm`), **Factory** (`AlgorithmFactory`, `GeneratorFactory`), and **Facade** (`SimulationFacade`) patterns—the system cleanly separated kinematic physics simulation from dispatch decision logic. This modularity enabled seamless side-by-side benchmarking between the baseline First-Come, First-Served (`FCFS`) policy and our constrained multi-objective **Smart Destination Dispatch (`SmartDD`)** algorithm, and allowed offloading live dispatch decisions to a physical **LILYGO T7 S3 (`ESP32-S3`)** microcontroller over Wi-Fi (`HTTP/JSON`) with zero modifications to the simulation engine or 3D GUI.

---

### 12.2 Summary of Empirical Results

Across headless multi-load benchmarks (`20`, `50`, and `100` passenger requests), automated verification suites, and live Hardware-in-the-Loop (HIL) runs, the system achieved the following key results:

1. **Superior Dispatch Efficiency (`SmartDD` vs. `FCFS`):**
   * Optimizing the multi-objective cost function $J(x) = \alpha \mu_W + \beta \mu_R + \gamma \sigma_D$ allowed `SmartDD` to group co-directional passenger trips, eliminate redundant floor stops, and prevent long-tail passenger starvation.
   * Compared to `FCFS`, `SmartDD` consistently reduced average passenger wait time ($\mu_W$), in-cabin ride duration ($\mu_R$), and service delay dispersion ($\sigma_D$) across both uniform and rush-hour traffic profiles while strictly enforcing physical cabin capacity (`max_persons`) and mass (`max_weight_kg`) invariants.

2. **Verified 3-Tier Graceful Degradation Under Congestion:**
   * Telemetry from the 50-request benchmark (`R1–R50`, 2 elevators `E1` and `E2`, floors `-2` to `20`) confirmed that the 3-tier fallback mechanism adapts dynamically to traffic saturation:
     * **Tier 1 (Strict SLA & Direction Compliance):** Handled all light-to-moderate arrivals (`R1–R42` as well as `R45`, `R46`, and `R48` on `E2`) within the target `max_wait_s` threshold.
     * **Tier 2 (Controlled SLA Relaxation):** Automatically engaged during peak queue congestion (`R43`, `R44`, `R47`, `R49`, and `R50` on `E1`), relaxing `max_wait_s` while preserving travel-direction consistency and hard capacity limits—avoiding **Tier 3** fallback and guaranteeing zero unserved requests.

3. **Bit-Exact Hardware-in-the-Loop (`ESP32-S3`) Parity & Real-Time Latency:**
   * Porting `SmartDD` to pure C (`esp32/smart_dd_esp32/`) using static memory buffers (`MAX_ELEVATORS=8`, `MAX_QUEUE=48`, `MAX_PASSENGERS=64`) produced **100% identical routing decisions and simulation KPIs** on the physical 240 MHz `ESP32-S3` chip as the local Python reference engine (`output/simulation_esp32.csv` matching `output/simulation_smart_dd.csv` at `5,117 bytes`).
   * On-chip C evaluation latency measured via USB Serial (`output/esp32_serial.log`) ranged from **`200 µs` (`0.20 ms` on `R1`)** under light load to **`97,979 µs` (`97.98 ms` on `R50`)** at peak queue depth—well within interactive real-time dispatch requirements (`< 150 ms`), while occupying only `76%` of flash (`1,002,652 bytes`) and `29%` of global SRAM (`95,904 bytes`).

4. **Comprehensive Automated Verification & Visual Validation:**
   * All **127 automated `pytest` tests** (`tests/`) across domain validation, request generation, DES kinematics, algorithmic edge cases, timeline interpolation, and end-to-end integration passed without error.
   * Synchronized execution was visually confirmed through the 3D Isometric "Elevator Race" GUI (`V_F/images/elevator_race_guipng.png`) and live hardware video recordings (`V_F/videos/ESP_proof.mp4` and `V_F/videos/RSP_screen_record.mp4`).

---

### 12.3 Future Extensions

* **Zone & Express Elevator Partitioning:** Extending `SmartDD` to support high-rise express/local shaft zoning and dynamic parking strategies during idle off-peak periods.
* **Persistent Binary Transport:** Replacing per-request `HTTP/1.1` connections with persistent `WebSocket` or binary `UART` framing to further minimize network serialization overhead on embedded controllers.
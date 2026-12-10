## 11. Hardware-in-the-Loop Microcontroller Integration (`ESP32-S3`)

To fulfill Assignment Requirement #11, the `SmartDD` elevator allocation algorithm was ported to **pure C** and deployed onto a physical **LILYGO T7 S3 (`ESP32-S3`, Dual-Core Xtensa LX7 @ 240 MHz)** microcontroller. The PC simulator in `src/` communicates wirelessly with the microcontroller over a local Wi-Fi hotspot (`HTTP/JSON`) while preserving the exact `ElevatorAlgorithm` Strategy interface.

### 11.1 Decoupled Hardware-in-the-Loop Architecture

Because `ElevatorSimulator` interacts strictly with the abstract `ElevatorAlgorithm` interface, decoupling the allocation decision engine from the PC required zero modifications to the building physics engine, CSV metrics logger, or 3D visualization GUI:

1. **PC Simulator Client (`RemoteEsp32Algorithm` in `src/transport/esp32_algorithm.py`):** Implements `ElevatorAlgorithm` using Python's standard library (`urllib.request` and `json`), forwarding building configuration (`/init`), post-stop elevator telemetry updates (`/state`), and incoming passenger requests (`/allocate`).
2. **ESP32-S3 Physical Controller (`esp32/smart_dd_esp32/smart_dd_esp32.ino`):** Runs an HTTP server on port `80` over Wi-Fi (`2.4 GHz`) and executes the `SmartDD` insertion and tier-fallback evaluation in pure C using fixed-size static buffers (`MAX_ELEVATORS=8`, `MAX_QUEUE=48`, `MAX_PASSENGERS=64`) to prevent heap fragmentation during real-time execution.

### 11.2 Wi-Fi HTTP/JSON Communication Contract

| Endpoint | Method | Direction | Payload & Purpose |
| :--- | :--- | :--- | :--- |
| `/health` | `GET` | PC $\to$ ESP32 | Verifies controller reachability and firmware status (`{"status":"ok","chip":"ESP32-S3","algorithm":"SmartDD-C"}`). |
| `/init` | `POST` | PC $\to$ ESP32 | Initializes building elevator specs (`floors`, `max_persons`, `max_weight_kg`, kinematics) and `SmartDD` scoring weights ($\alpha, \beta, \gamma$). |
| `/state` | `POST` | PC $\to$ ESP32 | Synchronizes each elevator's physical `time_s`, `floor`, `queue`, `persons`, `load_kg`, and `boarded_request_ids` after stops. |
| `/allocate` | `POST` | PC $\leftrightarrow$ ESP32 | Sends `request_id`, `time_s`, `src`, `dst`, `weight_kg`; returns chosen `elevator_id`, updated `queue`, active `tier`, and hardware compute latency (`compute_us`). |

### 11.3 Empirical Hardware Execution & Telemetry

Running the 50-passenger benchmark via `python main.py --esp32-url http://172.20.10.5` executed all 50 dispatch decisions (`R1–R50`) on the physical `ESP32-S3` chip and saved the resulting simulation metrics to `output/simulation_esp32.csv`:

```text
ESP-ROM:esp32s3-20210327
Connecting to Wi-Fi...
ESP32-S3 Ready! IP Address: [http://172.20.10.5](http://172.20.10.5)
HTTP SmartDD Server listening on port 80...
[ESP32-S3] /init => Initialized 2 elevators
...
[ESP32-S3] /allocate R43 (1 -> 11) => E1 (Tier 2, 62429 us)
[ESP32-S3] /allocate R44 (0 -> 7) => E1 (Tier 2, 75841 us)
[ESP32-S3] /allocate R45 (10 -> 0) => E2 (Tier 1, 31130 us)
[ESP32-S3] /allocate R46 (11 -> 19) => E2 (Tier 1, 31087 us)
[ESP32-S3] /allocate R47 (-1 -> 0) => E1 (Tier 2, 57511 us)
[ESP32-S3] /allocate R48 (0 -> 20) => E2 (Tier 1, 38919 us)
[ESP32-S3] /allocate R49 (17 -> 5) => E1 (Tier 2, 73625 us)
[ESP32-S3] /allocate R50 (3 -> 11) => E1 (Tier 2, 97979 us)
```

#### Key Hardware Observations

* **Microsecond Compute Latency:** Across all 50 requests (`R1–R50`), on-chip evaluation in C ranged from `0.20 ms` (`200 us` on `R1`) under light queue load up to `97.98 ms` (`97,979 us` on `R50`) at peak queue depth—well within interactive real-time dispatch requirements.
* **3-Tier Fallback Behavior:** Early and moderate requests (`R1–R42`, plus `R45`, `R46`, `R48` on `E2`) were satisfied under `Tier 1` (strict wait-time target compliance), while peak congestion requests (`R43`, `R44`, `R47`, `R49`, `R50` on `E1`) seamlessly activated `Tier 2` wait-time relaxation without violating hard passenger/weight limits or direction consistency.
* **Full Hardware Serial Telemetry Log:** [`output/esp32_serial.log`](../output/esp32_serial.log)

![Live Hardware-in-the-Loop verification showing ESP32-S3 serial telemetry alongside the Python simulator](docs/images/esp32_hil_proof.png)
*Figure 11.1: Live Hardware-in-the-Loop verification showing ESP32-S3 serial telemetry alongside the Python simulator.*
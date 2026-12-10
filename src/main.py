"""Benchmark across multiple load levels and run main 3D GUI / ESP32 simulation."""
import argparse
from pathlib import Path
import tkinter as tk

from gui.app import ElevatorSimulatorGUI
from simulator.benchmark import BenchmarkRunner
from simulator.elevator_simulator import ElevatorSimulator
from simulator.simulation_facade import SimulationFacade
from transport.esp32_algorithm import RemoteEsp32Algorithm
from algorithm.algorithm_factory import AlgorithmFactory

def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Elevator Dispatch Simulator")
    parser.add_argument(
        "--no-gui",
        action="store_true",
        help="Run headless CLI benchmark without opening the 3D GUI",
    )
    parser.add_argument(
        "--requests",
        type=int,
        default=50,
        help="Number of requests in the main GUI run (default: 50)",
    )
    parser.add_argument(
        "--benchmark-all",
        action="store_true",
        help="Run the load-sensitivity benchmark (20/50/100 requests)",
    )
    parser.add_argument(
        "--esp32-url",
        type=str,
        default=None,
        help="Optional ESP32-S3 base URL (e.g. http://192.168.1.50) for hardware-in-the-loop",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    config_path = project_root / "configs" / "example.config.json"
    output_dir = project_root / "output"

    # --- 1. Benchmark across multiple load levels (for Section 12) ---
    if args.benchmark_all:
        facade = SimulationFacade(config_path)
        print("\n" + "=" * 80)
        print("LOAD-SENSITIVITY BENCHMARK (FCFS vs SmartDD)")
        print("=" * 80)

        for n in (20, 50, 100):
            requests = facade.generate_requests(
                source_type="rush_hour",
                num_requests=n,
                duration_s=float(n) * 4.5,  # keep arrival rate constant
            )
            _, table = facade.run_benchmark(
                algorithm_names=["fcfs", "smart_dd"],
                requests=requests,
                output_dir=output_dir / f"n{n}",
            )
            print(f"\n--- Load: {n} passengers (arrival rate ~1 per 4.5s) ---")
            print(table)

        # Summary comparison
        print("\n" + "=" * 80)
        print("TREND SUMMARY")
        print("=" * 80)
        print(f"{'Load':<8} {'FCFS AvgWait':<15} {'SmartDD AvgWait':<18} {'Improvement':<15}")
        print("-" * 60)
        for n in (20, 50, 100):
            requests = facade.generate_requests(
                source_type="rush_hour",
                num_requests=n,
                duration_s=float(n) * 4.5,
            )
            results, _ = facade.run_benchmark(
                algorithm_names=["fcfs", "smart_dd"],
                requests=requests,
            )
            fcfs_wait = results["fcfs"].metrics.avg_wait_time_s
            smart_wait = results["smart_dd"].metrics.avg_wait_time_s
            improvement = (fcfs_wait - smart_wait) / max(fcfs_wait, 1e-6) * 100
            print(f"{n:<8} {fcfs_wait:<15.2f} {smart_wait:<18.2f} {improvement:+.1f}%")

    # --- 2. Main simulation (Local SmartDD or Hardware-in-the-Loop ESP32-S3) ---
    facade = SimulationFacade(config_path)
    requests = facade.generate_requests(
        source_type="rush_hour",
        num_requests=args.requests,
        duration_s=float(args.requests) * 4.5,
    )

    if args.esp32_url:
        output_dir.mkdir(parents=True, exist_ok=True)
        fcfs_algo = AlgorithmFactory.create("fcfs", facade.config)
        fcfs_res = ElevatorSimulator(facade.config, fcfs_algo).run(requests)

        esp_algo = AlgorithmFactory.create(
            "esp32", facade.config, base_url=args.esp32_url
        )
        esp_res = ElevatorSimulator(facade.config, esp_algo).run(requests)

        fcfs_res.to_csv(output_dir / "simulation_fcfs.csv")
        esp_res.to_csv(output_dir / "simulation_esp32.csv")

        results = {"fcfs": fcfs_res, "smart_dd": esp_res}
        runner = BenchmarkRunner(config=facade.config, requests=requests)
        table = runner.format_comparison_table(results)
    else:
        results, table = facade.run_benchmark(
            algorithm_names=["fcfs", "smart_dd"],
            requests=requests,
            output_dir=output_dir,
        )

    print(f"\nBuilding: {facade.config.building.name} | Requests: {len(requests)}")
    print(table)

    if not args.no_gui:
        root = tk.Tk()
        ElevatorSimulatorGUI(
            root=root,
            default_config_path=config_path,
            facade=facade,
            requests=requests,
            results=results,
        )
        root.mainloop()


if __name__ == "__main__":
    main()
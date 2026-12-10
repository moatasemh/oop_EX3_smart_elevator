import copy
from algorithm.algorithm_factory import AlgorithmFactory
from models.request import Request
from models.simulation_config import SimulationConfig
from simulator.elevator_simulator import ElevatorSimulator
from simulator.simulation_models import SimulationResult


class BenchmarkRunner:
    """Runs multiple allocation strategies on identical inputs and formats a comparison table."""

    def __init__(self, config: SimulationConfig, requests: list[Request]):
        self.config = config
        self.requests = requests

    def run_all(self, algorithm_names: list[str]) -> dict[str, SimulationResult]:
        results: dict[str, SimulationResult] = {}
        for algo_name in algorithm_names:
            cfg_copy = copy.deepcopy(self.config)
            req_copy = copy.deepcopy(self.requests)
            algorithm = AlgorithmFactory.create(algo_name, cfg_copy)
            simulator = ElevatorSimulator(cfg_copy, algorithm)
            results[algo_name] = simulator.run(req_copy)
        return results

    @staticmethod
    def format_comparison_table(results: dict[str, SimulationResult]) -> str:
        header = (
            f"{'Algorithm':<12} | {'Done':<7} | {'AvgWait(s)':<10} | {'MaxWait(s)':<10} | "
            f"{'AvgRide(s)':<10} | {'AvgTotal(s)':<11} | {'StdTotal(s)':<11} | "
            f"{'Stops':<6} | {'Floors':<7}"
        )
        sep = "-" * len(header)
        lines = [sep, header, sep]

        for res in results.values():
            m = res.metrics
            done_str = f"{m.completed_requests}/{m.total_requests}"
            lines.append(
                f"{m.algorithm_name:<12} | {done_str:<7} | {m.avg_wait_time_s:<10.2f} | "
                f"{m.max_wait_time_s:<10.2f} | {m.avg_ride_time_s:<10.2f} | "
                f"{m.avg_total_time_s:<11.2f} | {m.std_total_time_s:<11.2f} | "
                f"{m.total_stops:<6d} | {m.total_floors_traveled:<7d}"
            )
        lines.append(sep)
        return "\n".join(lines)
from pathlib import Path
from typing import Optional
from algorithm.algorithm_factory import AlgorithmFactory
from generator.generator_factory import GeneratorFactory
from models.request import Request
from models.simulation_config import SimulationConfig
from simulator.benchmark import BenchmarkRunner
from simulator.elevator_simulator import ElevatorSimulator
from simulator.simulation_models import SimulationResult


class SimulationFacade:
    """
    Facade Pattern providing a unified, high-level API over configuration loading,
    request generation, algorithm instantiation, simulation execution, and reporting.
    Used by both CLI entry points (main.py) and the GUI layer.
    """

    def __init__(self, config_path: str | Path):
        self.config_path = Path(config_path)
        self.config: SimulationConfig = SimulationConfig.from_json(str(self.config_path))

    def generate_requests(
        self,
        source_type: str = "rush_hour",
        **kwargs,
    ) -> list[Request]:
        provider = GeneratorFactory.create(
            source_type=source_type,
            config=self.config,
            **kwargs,
        )
        return provider.get_requests()

    def run_single(
        self,
        algorithm_name: str,
        requests: list[Request],
        export_csv_path: Optional[str | Path] = None,
    ) -> SimulationResult:
        algorithm = AlgorithmFactory.create(algorithm_name, self.config)
        simulator = ElevatorSimulator(self.config, algorithm)
        result = simulator.run(requests)
        if export_csv_path is not None:
            result.to_csv(export_csv_path)
        return result

    def run_benchmark(
        self,
        algorithm_names: list[str],
        requests: list[Request],
        output_dir: Optional[str | Path] = None,
    ) -> tuple[dict[str, SimulationResult], str]:
        runner = BenchmarkRunner(config=self.config, requests=requests)
        results = runner.run_all(algorithm_names)
        table = BenchmarkRunner.format_comparison_table(results)

        if output_dir is not None:
            out_path = Path(output_dir)
            for algo_key, res in results.items():
                res.to_csv(out_path / f"simulation_{algo_key}.csv")

        return results, table
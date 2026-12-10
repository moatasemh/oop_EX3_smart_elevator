"""Tests for SimulationFacade orchestration."""
from pathlib import Path

from simulator.simulation_facade import SimulationFacade


class TestFacadeGeneration:
    def test_generate_uniform(self, example_config):
        facade = SimulationFacade.__new__(SimulationFacade)
        facade.config = example_config
        reqs = facade.generate_requests(source_type="uniform",
                                        num_requests=10, duration_s=30.0)
        assert len(reqs) == 10


class TestFacadeRunSingle:
    def test_run_single_returns_result(self, example_config):
        facade = SimulationFacade.__new__(SimulationFacade)
        facade.config = example_config
        reqs = facade.generate_requests(num_requests=5, duration_s=20.0)
        result = facade.run_single("fcfs", reqs)
        assert result.algorithm_name == "FCFS"
        assert result.metrics.total_requests == 5


class TestFacadeBenchmark:
    def test_run_benchmark_returns_all_algorithms(self, example_config, tmp_path):
        facade = SimulationFacade.__new__(SimulationFacade)
        facade.config = example_config
        reqs = facade.generate_requests(num_requests=5, duration_s=20.0)
        results, table = facade.run_benchmark(
            algorithm_names=["fcfs", "smart_dd"],
            requests=reqs,
            output_dir=tmp_path,
        )
        assert set(results.keys()) == {"fcfs", "smart_dd"}
        assert "FCFS" in table and "SmartDD" in table
        # CSVs generated
        assert (tmp_path / "simulation_fcfs.csv").exists()
        assert (tmp_path / "simulation_smart_dd.csv").exists()
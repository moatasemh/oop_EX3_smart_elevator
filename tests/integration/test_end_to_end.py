"""Full pipeline: JSON -> requests -> simulation -> output CSV."""
from pathlib import Path


class TestEndToEnd:
    def test_full_pipeline_produces_valid_csv(self, example_config, tmp_path):
        from simulator.simulation_facade import SimulationFacade

        facade = SimulationFacade.__new__(SimulationFacade)
        facade.config = example_config

        reqs = facade.generate_requests(
            source_type="rush_hour", num_requests=15, duration_s=60.0,
        )
        results, _ = facade.run_benchmark(
            algorithm_names=["fcfs", "smart_dd"],
            requests=reqs,
            output_dir=tmp_path,
        )

        csv_path = tmp_path / "simulation_smart_dd.csv"
        assert csv_path.exists()
        content = csv_path.read_text(encoding="utf-8")
        header = content.split("\n")[0]
        assert "time_s" in header
        assert "elevator_id" in header
        assert "event_type" in header
        assert "ALLOCATION" in content
        assert "STOP" in content

        # All requests completed
        for r in results.values():
            assert r.metrics.completed_requests == r.metrics.total_requests


class TestReproducibility:
    def test_same_seed_produces_same_metrics(self, example_config):
        from simulator.simulation_facade import SimulationFacade

        def run():
            facade = SimulationFacade.__new__(SimulationFacade)
            facade.config = example_config
            reqs = facade.generate_requests(num_requests=10, duration_s=30.0)
            result = facade.run_single("smart_dd", reqs)
            return result.metrics.avg_wait_time_s

        assert run() == run()
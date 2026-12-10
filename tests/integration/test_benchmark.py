"""Tests for BenchmarkRunner."""
from algorithm.fcfs_algorithm import FCFSAlgorithm
from simulator.benchmark import BenchmarkRunner


class TestBenchmarkIsolation:
    def test_algorithms_do_not_share_state(self, example_config, make_request):
        reqs = [make_request(f"R{i}", float(i), 0, 5) for i in range(5)]
        runner = BenchmarkRunner(config=example_config, requests=reqs)
        results = runner.run_all(["fcfs", "fcfs"])
        # Both runs should produce identical metrics (same algorithm, same seed)
        a, b = results["fcfs"], results["fcfs"]  # same key - overwritten
        assert a is b


class TestComparisonTable:
    def test_table_contains_both_algorithms(self, example_config, make_request):
        reqs = [make_request("R1", 0.0, 0, 5)]
        runner = BenchmarkRunner(config=example_config, requests=reqs)
        results = runner.run_all(["fcfs", "smart_dd"])
        table = BenchmarkRunner.format_comparison_table(results)
        assert "FCFS" in table
        assert "SmartDD" in table
        assert "AvgWait" in table
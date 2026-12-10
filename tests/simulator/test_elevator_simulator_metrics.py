"""Tests for SimulationMetrics computation."""
from algorithm.fcfs_algorithm import FCFSAlgorithm
from models.request import Request
from simulator.elevator_simulator import ElevatorSimulator


class TestMetricsSanity:
    def test_empty_run_has_zero_metrics(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        result = ElevatorSimulator(single_elevator_config, alg).run([])
        m = result.metrics
        assert m.avg_wait_time_s == 0.0
        assert m.max_wait_time_s == 0.0
        assert m.total_stops == 0

    def test_single_passenger_metrics_consistent(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        result = ElevatorSimulator(single_elevator_config, alg).run(
            [Request("R1", 0.0, 0, 5)]
        )
        m = result.metrics
        assert m.completed_requests == 1
        assert m.avg_wait_time_s >= 0
        assert m.max_wait_time_s == m.avg_wait_time_s
        assert m.std_wait_time_s == 0.0
        assert m.total_floors_traveled >= 5

    def test_std_zero_when_all_completions_identical(self, single_elevator_config):
        # Single passenger - no variance
        alg = FCFSAlgorithm(single_elevator_config)
        result = ElevatorSimulator(single_elevator_config, alg).run(
            [Request("R1", 0.0, 0, 5)]
        )
        assert result.metrics.std_total_time_s == 0.0

    def test_avg_total_equals_avg_wait_plus_avg_ride(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        result = ElevatorSimulator(single_elevator_config, alg).run(
            [Request("R1", 0.0, 0, 3), Request("R2", 1.0, 2, 5)]
        )
        m = result.metrics
        assert abs(m.avg_total_time_s - (m.avg_wait_time_s + m.avg_ride_time_s)) < 1e-6


class TestTierCounters:
    def test_fcfs_metrics_have_no_tier_counters(self, single_elevator_config):
        """FCFS has no tiers - counters must default to 0."""
        alg = FCFSAlgorithm(single_elevator_config)
        result = ElevatorSimulator(single_elevator_config, alg).run(
            [Request("R1", 0.0, 0, 5)]
        )
        assert result.metrics.tier2_relaxations == 0
        assert result.metrics.tier3_relaxations == 0
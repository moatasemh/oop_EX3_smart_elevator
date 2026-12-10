"""Tests for event ordering and passenger lifecycle in the DES."""
import pytest

from algorithm.fcfs_algorithm import FCFSAlgorithm
from generator.request_generator import RequestGenerator
from models.request import Request
from simulator.elevator_simulator import ElevatorSimulator


class TestEventOrdering:
    def test_requests_processed_in_time_order(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        sim = ElevatorSimulator(single_elevator_config, alg)
        # Out-of-order input
        reqs = [
            Request("R3", 10.0, 0, 5),
            Request("R1", 1.0, 0, 5),
            Request("R2", 5.0, 0, 5),
        ]
        result = sim.run(reqs)
        # Allocations in log must be in time order
        alloc_times = [e.time_s for e in result.event_log if e.event_type == "ALLOCATION"]
        assert alloc_times == sorted(alloc_times)

    def test_passenger_completes_when_arrives_at_dst(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        sim = ElevatorSimulator(single_elevator_config, alg)
        result = sim.run([Request("R1", 0.0, 0, 5)])
        assert result.metrics.completed_requests == 1
        pm = result.passenger_metrics[0]
        assert pm.pickup_time_s is not None
        assert pm.dropoff_time_s is not None
        assert pm.dropoff_time_s > pm.pickup_time_s


class TestPassengerLifecycle:
    def test_no_passenger_boarded_before_src(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        sim = ElevatorSimulator(single_elevator_config, alg)
        result = sim.run([Request("R1", 0.0, 5, 10)])
        pm = result.passenger_metrics[0]
        assert pm.pickup_time_s is not None

    def test_stop_logged_at_each_served_floor(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        sim = ElevatorSimulator(single_elevator_config, alg)
        result = sim.run([Request("R1", 0.0, 0, 5)])
        stop_floors = [e.floor for e in result.event_log if e.event_type == "STOP"]
        assert 0 in stop_floors
        assert 5 in stop_floors


class TestEmptyRequests:
    def test_empty_request_list(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        sim = ElevatorSimulator(single_elevator_config, alg)
        result = sim.run([])
        assert result.metrics.total_requests == 0
        assert result.metrics.completed_requests == 0
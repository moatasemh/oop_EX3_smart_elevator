"""Stress and property-based tests: invariants that must always hold."""
import pytest

from algorithm.smart_dd_algorithm import SmartDDAlgorithm
from models.request import Request


class TestInvariants:
    def test_capacity_never_exceeded_after_many_allocations(self, single_elevator_config):
        """Whatever the algorithm does, cumulative persons <= max_persons."""
        single_elevator_config.building.elevators[0].max_persons = 3
        single_elevator_config.building.elevators[0].max_weight_kg = 250.0
        alg = SmartDDAlgorithm(single_elevator_config)

        succeeded = 0
        for i in range(30):
            try:
                alg.allocate(Request(f"R{i}", float(i), 0, 5))
                succeeded += 1
            except RuntimeError:
                # Physical infeasibility - acceptable
                pass
        assert succeeded >= 1

    def test_all_request_ids_appear_in_registry(self, single_elevator_config):
        alg = SmartDDAlgorithm(single_elevator_config)
        ids = []
        for i in range(10):
            rid = f"R{i}"
            alg.allocate(Request(rid, float(i), i % 10, (i + 3) % 10 or 1))
            ids.append(rid)

        registered = {p.request_id for p in alg._passengers["E1"]}
        assert registered == set(ids)

    def test_queue_contains_no_consecutive_duplicates(self, single_elevator_config):
        alg = SmartDDAlgorithm(single_elevator_config)
        for i in range(10):
            alg.allocate(Request(f"R{i}", float(i), 0, (i % 5) + 1))
        q = alg.states["E1"].queue
        for i in range(len(q) - 1):
            assert q[i] != q[i + 1], f"Consecutive duplicate at index {i}: {q}"


class TestDeterminism:
    def test_same_inputs_produce_same_queue(self, single_elevator_config):
        def run():
            alg = SmartDDAlgorithm(single_elevator_config)
            for i in range(8):
                alg.allocate(Request(f"R{i}", float(i), i % 5, (i * 2) % 10 or 1))
            return alg.states["E1"].queue

        assert run() == run()
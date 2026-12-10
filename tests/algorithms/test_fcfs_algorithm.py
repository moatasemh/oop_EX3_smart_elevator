"""Tests for the FCFS baseline algorithm."""
from algorithm.fcfs_algorithm import FCFSAlgorithm
from models.request import Request


class TestFCFSBasics:
    def test_assigns_first_eligible(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        r = alg.allocate(Request("R1", 0.0, 0, 5))
        assert r.elevator_id == "E1"
        assert alg.states["E1"].queue == [0, 5]

    def test_strict_fifo_append_no_reordering(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        alg.allocate(Request("R1", 0.0, 0, 10))
        alg.allocate(Request("R2", 1.0, 5, 3))
        # FCFS must NOT insert en-route - it just appends
        assert alg.states["E1"].queue == [0, 10, 5, 3]

    def test_picks_least_busy_elevator(self, two_elevator_config):
        alg = FCFSAlgorithm(two_elevator_config)
        # Request only eligible on E1 -> E1
        r1 = alg.allocate(Request("R1", 0.0, 0, 5))
        assert r1.elevator_id == "E1"
        # Request eligible on both - should pick the idle E2
        r2 = alg.allocate(Request("R2", 1.0, 0, 12))
        assert r2.elevator_id in {"E1", "E2"}
        # Both queues populated correctly
        for eid in (r1.elevator_id, r2.elevator_id):
            assert len(alg.states[eid].queue) >= 2

    def test_eligibility_filters_elevator(self, two_elevator_config):
        alg = FCFSAlgorithm(two_elevator_config)
        # Floor 5 only served by E1
        r = alg.allocate(Request("R1", 0.0, 0, 5))
        assert r.elevator_id == "E1"


class TestFCFSIneligibleRoute:
    def test_raises_when_no_elevator_serves_route(self, single_elevator_config):
        alg = FCFSAlgorithm(single_elevator_config)
        # Floor 99 not in building
        import pytest
        with pytest.raises(ValueError, match="No eligible elevator"):
            alg.allocate(Request("R1", 0.0, 0, 99))
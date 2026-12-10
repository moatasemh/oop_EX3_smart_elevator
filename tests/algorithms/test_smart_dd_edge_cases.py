"""Edge cases that are easy to miss: second-occurrence pickup, empty queues, etc."""
from algorithm.smart_dd_algorithm import SmartDDAlgorithm
from models.elevator_state import ElevatorState
from models.request import Request


class TestSecondOccurrencePickup:
    def test_second_occurrence_pickup_when_full_at_first(self, two_elevator_config):
        """Reproduces the historical bug: pickup at src after first occurrence."""
        two_elevator_config.building.elevators[0].max_persons = 2
        two_elevator_config.building.elevators[1].floors = {0}  # disable E2 for route

        alg = SmartDDAlgorithm(two_elevator_config)
        # Ensure only E1 serves full route
        alg.elevators["E2"].floors = {0}

        alg.allocate(Request("R1", 0.0, 5, 10))
        alg.allocate(Request("R2", 0.5, 5, 10))
        alg.update_state(ElevatorState(
            elevator_id="E1", time_s=5.0, floor=5, queue=[10],
            persons=2, load_kg=150.0, boarded_request_ids=["R1", "R2"],
        ))
        # Now at floor 5 with 2 onboard (full), new passenger 5->15
        alg.allocate(Request("R3", 6.0, 5, 15))
        q = alg.states["E1"].queue
        # Must not be forbidden - passenger picks up at *second* 5 stop
        assert 5 in q and 15 in q


class TestEmptyAndFullQueues:
    def test_empty_queue_single_passenger(self, single_elevator_config):
        alg = SmartDDAlgorithm(single_elevator_config)
        alg.allocate(Request("R1", 0.0, 3, 7))
        assert alg.states["E1"].queue == [3, 7]

    def test_many_requests_do_not_crash(self, single_elevator_config):
        alg = SmartDDAlgorithm(single_elevator_config)
        for i in range(15):
            alg.allocate(Request(f"R{i}", float(i), 0, 5))
        # Whatever queue formed - should be non-empty and valid
        assert alg.states["E1"].queue


class TestRouteEligibility:
    def test_only_eligible_elevators_considered(self, two_elevator_config):
        alg = SmartDDAlgorithm(two_elevator_config)
        # Floor 5 only served by E1
        r = alg.allocate(Request("R1", 0.0, 0, 5))
        assert r.elevator_id == "E1"

    def test_raises_when_no_elevator_serves_route(self, single_elevator_config):
        import pytest
        alg = SmartDDAlgorithm(single_elevator_config)
        with pytest.raises(ValueError, match="No eligible elevator"):
            alg.allocate(Request("R1", 0.0, 0, 999))


class TestStateWithoutBoardings:
    def test_update_state_without_boarded_ids_uses_heuristic(self, single_elevator_config):
        """Fallback path for ESP32 which may not report exact boardings."""
        alg = SmartDDAlgorithm(single_elevator_config)
        alg.allocate(Request("R1", 0.0, 0, 5))
        # No boarded_request_ids provided
        alg.update_state(ElevatorState(
            elevator_id="E1", time_s=2.0, floor=0, queue=[5],
            persons=1, load_kg=75.0,
        ))
        # Passenger must be marked as picked up by heuristic
        assert any(p.request_id == "R1" and p.picked_up for p in alg._passengers["E1"])
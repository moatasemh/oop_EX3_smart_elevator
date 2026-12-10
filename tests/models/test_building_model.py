"""Tests for the Building aggregate root."""
import pytest

from models.building import Building
from models.elevator import Elevator


def _elev(id_: str, floors: set[int]) -> Elevator:
    return Elevator(
        elevator_id=id_, floors=floors, initial_floor=min(floors),
        max_weight_kg=500.0, max_persons=8,
        door_open_s=1.0, door_close_s=1.0,
        max_speed_floors_per_s=2.0, acceleration_floors_per_s2=1.0,
        boarding_time_s=__import__("models.boarding_time_config",
                                   fromlist=["BoardingTimeConfig"]).BoardingTimeConfig(1.5, 0.3, 0.5),
    )


class TestEligibility:
    def test_only_serving_elevators_returned(self):
        b = Building(
            name="B", floors={0, 1, 2, 3},
            elevators=[_elev("E1", {0, 1, 2}), _elev("E2", {1, 2, 3})],
        )
        assert {e.id for e in b.get_eligible_elevators(1, 2)} == {"E1", "E2"}
        assert {e.id for e in b.get_eligible_elevators(0, 3)} == set()

    def test_has_valid_elevator_true_when_any_serves(self):
        b = Building(
            name="B", floors={0, 1}, elevators=[_elev("E1", {0, 1})],
        )
        assert b.has_valid_elevator(0, 1)

    def test_has_valid_elevator_false_when_none(self):
        b = Building(
            name="B", floors={0, 1, 2}, elevators=[_elev("E1", {0, 1})],
        )
        assert not b.has_valid_elevator(0, 2)


class TestValidODPairs:
    def test_returns_non_identical_pairs_only(self):
        b = Building(name="B", floors={0, 1}, elevators=[_elev("E1", {0, 1})])
        pairs = b.get_valid_od_pairs()
        assert (0, 1) in pairs and (1, 0) in pairs
        assert (0, 0) not in pairs and (1, 1) not in pairs

    def test_excludes_pairs_no_elevator_serves(self):
        b = Building(
            name="B", floors={0, 1, 2},
            elevators=[_elev("E1", {0, 1})],
        )
        pairs = b.get_valid_od_pairs()
        assert (0, 2) not in pairs
        assert (2, 0) not in pairs


class TestBuildingFromDict:
    def test_rejects_duplicate_elevator_id(self):
        payload = {
            "name": "B", "floors": {"min": 0, "max": 3},
            "elevators": [
                {"id": "E1", "floors": [0, 1], "initial_floor": 0,
                 "max_weight_kg": 500, "max_persons": 4,
                 "door_open_s": 1, "door_close_s": 1,
                 "max_speed_floors_per_s": 2, "acceleration_floors_per_s2": 1,
                 "boarding_time_s": {"mean": 1.5, "std": 0.3, "min": 0.5}},
                {"id": "E1", "floors": [0, 1], "initial_floor": 0,
                 "max_weight_kg": 500, "max_persons": 4,
                 "door_open_s": 1, "door_close_s": 1,
                 "max_speed_floors_per_s": 2, "acceleration_floors_per_s2": 1,
                 "boarding_time_s": {"mean": 1.5, "std": 0.3, "min": 0.5}},
            ],
        }
        with pytest.raises(ValueError, match="Duplicate elevator id"):
            Building.from_dict(payload)

    def test_rejects_elevator_serving_floor_outside_building(self):
        payload = {
            "name": "B", "floors": {"min": 0, "max": 2},
            "elevators": [{
                "id": "E1", "floors": [0, 1, 5], "initial_floor": 0,
                "max_weight_kg": 500, "max_persons": 4,
                "door_open_s": 1, "door_close_s": 1,
                "max_speed_floors_per_s": 2, "acceleration_floors_per_s2": 1,
                "boarding_time_s": {"mean": 1.5, "std": 0.3, "min": 0.5},
            }],
        }
        with pytest.raises(ValueError, match="serves floors outside"):
            Building.from_dict(payload)
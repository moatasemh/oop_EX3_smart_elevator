"""Tests for the Elevator entity and its JSON parsing."""
import pytest

from models.boarding_time_config import BoardingTimeConfig
from models.elevator import Elevator


def _minimal_elevator_dict(**overrides) -> dict:
    base = {
        "id": "E1",
        "floors": {"min": 0, "max": 10},
        "initial_floor": 0,
        "max_weight_kg": 500.0,
        "max_persons": 8,
        "door_open_s": 1.0,
        "door_close_s": 1.0,
        "max_speed_floors_per_s": 2.0,
        "acceleration_floors_per_s2": 1.0,
        "boarding_time_s": {"mean": 1.5, "std": 0.3, "min": 0.5},
    }
    base.update(overrides)
    return base


class TestElevatorFromDict:
    def test_valid_payload(self):
        e = Elevator.from_dict(_minimal_elevator_dict())
        assert e.id == "E1"
        assert e.floors == set(range(0, 11))
        assert e.max_persons == 8
        assert e.boarding_time_s.mean == 1.5

    def test_rejects_empty_id(self):
        with pytest.raises(ValueError, match="non-empty string"):
            Elevator.from_dict(_minimal_elevator_dict(id=""))

    def test_rejects_initial_floor_outside_service(self):
        with pytest.raises(ValueError, match="not in its served floors"):
            Elevator.from_dict(_minimal_elevator_dict(initial_floor=99))

    def test_rejects_non_positive_max_weight(self):
        with pytest.raises(ValueError, match="max_weight_kg must be a number > 0"):
            Elevator.from_dict(_minimal_elevator_dict(max_weight_kg=0))

    def test_rejects_non_positive_max_speed(self):
        with pytest.raises(ValueError, match="max_speed_floors_per_s"):
            Elevator.from_dict(_minimal_elevator_dict(max_speed_floors_per_s=-1))

    def test_rejects_zero_max_persons(self):
        with pytest.raises(ValueError, match="max_persons must be an integer >= 1"):
            Elevator.from_dict(_minimal_elevator_dict(max_persons=0))

    def test_rejects_negative_door_time(self):
        with pytest.raises(ValueError, match="door_open_s"):
            Elevator.from_dict(_minimal_elevator_dict(door_open_s=-0.1))

    def test_rejects_missing_key(self):
        payload = _minimal_elevator_dict()
        del payload["acceleration_floors_per_s2"]
        with pytest.raises(ValueError, match="Missing required keys"):
            Elevator.from_dict(payload)


class TestCheckFloor:
    def _elevator(self, floors: set[int]) -> Elevator:
        return Elevator(
            elevator_id="E1", floors=floors, initial_floor=min(floors),
            max_weight_kg=500.0, max_persons=8,
            door_open_s=1.0, door_close_s=1.0,
            max_speed_floors_per_s=2.0, acceleration_floors_per_s2=1.0,
            boarding_time_s=BoardingTimeConfig(1.5, 0.3, 0.5),
        )

    def test_serves_both_floors(self):
        e = self._elevator({0, 1, 2, 3})
        assert e.check_floor(0, 3)

    def test_rejects_when_src_outside(self):
        e = self._elevator({0, 1, 2, 3})
        assert not e.check_floor(5, 2)

    def test_rejects_when_dst_outside(self):
        e = self._elevator({0, 1, 2, 3})
        assert not e.check_floor(2, 5)

    def test_rejects_when_both_outside(self):
        e = self._elevator({0, 1})
        assert not e.check_floor(5, 6)
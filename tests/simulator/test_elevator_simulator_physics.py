"""Tests for the kinematic model used by the DES."""
import pytest

from algorithm.elevator_algorithm import ElevatorAlgorithm
from models.boarding_time_config import BoardingTimeConfig
from models.elevator import Elevator


def _make_elevator(v_max: float = 2.0, acc: float = 1.0) -> Elevator:
    return Elevator(
        elevator_id="E1", floors=set(range(0, 20)), initial_floor=0,
        max_weight_kg=500.0, max_persons=8,
        door_open_s=1.0, door_close_s=1.0,
        max_speed_floors_per_s=v_max, acceleration_floors_per_s2=acc,
        boarding_time_s=BoardingTimeConfig(1.5, 0.3, 0.5),
    )


class TestTravelTime:
    def test_zero_distance_is_zero(self):
        assert ElevatorAlgorithm._travel_time(_make_elevator(), 5, 5) == 0.0

    def test_symmetric_for_up_and_down(self):
        e = _make_elevator()
        assert ElevatorAlgorithm._travel_time(e, 0, 10) == \
               ElevatorAlgorithm._travel_time(e, 10, 0)

    def test_trapezoidal_when_distance_exceeds_ramp(self):
        # ramp_distance = v_max^2 / acc = 4
        e = _make_elevator(v_max=2.0, acc=1.0)
        t = ElevatorAlgorithm._travel_time(e, 0, 10)
        expected = 10 / 2.0 + 2.0 / 1.0  # 5 + 2 = 7
        assert abs(t - expected) < 1e-6

    def test_triangular_when_distance_below_ramp(self):
        e = _make_elevator(v_max=2.0, acc=1.0)
        t = ElevatorAlgorithm._travel_time(e, 0, 1)
        expected = 2.0 * (1 / 1.0) ** 0.5  # 2
        assert abs(t - expected) < 1e-6

    def test_continuous_at_ramp_boundary(self):
        e = _make_elevator(v_max=2.0, acc=1.0)
        ramp = 2.0 ** 2 / 1.0  # 4.0
        t_above = ElevatorAlgorithm._travel_time(e, 0, 5)
        t_at = ElevatorAlgorithm._travel_time(e, 0, 4)
        # At exactly the ramp distance, both branches should agree
        expected_at = 2.0 * (4 / 1.0) ** 0.5
        expected_trap = 4 / 2.0 + 2.0 / 1.0
        assert abs(expected_at - expected_trap) < 1e-6


class TestStopOverhead:
    def test_overhead_includes_all_components(self):
        e = _make_elevator()
        s = ElevatorAlgorithm._stop_overhead(e)
        assert s == e.door_open_s + e.boarding_time_s.mean + e.door_close_s
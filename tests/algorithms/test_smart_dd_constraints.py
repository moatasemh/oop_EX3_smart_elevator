"""Additional constraint tests: direction reversal counting, prefix sums, tie-break."""
from algorithm.smart_dd_algorithm import SmartDDAlgorithm
from models.elevator_state import ElevatorState
from models.request import Request


class TestDirectionProfile:
    def test_direction_profile_monotonic_up(self):
        f, r = SmartDDAlgorithm._direction_profile(0, [1, 3, 5])
        assert f == 1 and r == 0

    def test_direction_profile_monotonic_down(self):
        f, r = SmartDDAlgorithm._direction_profile(5, [3, 1])
        assert f == -1 and r == 0

    def test_direction_profile_single_reversal(self):
        f, r = SmartDDAlgorithm._direction_profile(0, [5, 2])
        assert f == 1 and r == 1

    def test_direction_profile_stays_flat(self):
        f, r = SmartDDAlgorithm._direction_profile(0, [0, 0, 0])
        assert f == 0 and r == 0

    def test_direction_profile_multiple_reversals(self):
        f, r = SmartDDAlgorithm._direction_profile(0, [1, 2, 1, 2])
        assert f == 1 and r == 2


class TestLexicographicTieBreak:
    def test_prefers_smaller_queue_length_on_equal_cost(self, single_elevator_config):
        # Queue that would produce identical J with and without return trip
        alg = SmartDDAlgorithm(single_elevator_config)
        alg.update_state(ElevatorState("E1", 0.0, 3, [5]))
        alg.allocate(Request("R1", 0.0, 5, 8))
        # Must not add spurious return
        assert alg.states["E1"].queue == [5, 8]
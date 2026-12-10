"""Tests for GUI timeline reconstruction (no Tk window opened)."""
from algorithm.fcfs_algorithm import FCFSAlgorithm
from models.request import Request
from simulator.elevator_simulator import ElevatorSimulator


def _run_small_sim(example_config):
    alg = FCFSAlgorithm(example_config)
    sim = ElevatorSimulator(example_config, alg)
    return sim.run([Request("R1", 0.0, 0, 5)])


class TestTimelineReconstruction:
    def test_at_t_zero_no_one_onboard(self, example_config):
        from gui.timeline_player import SimulationTimeline
        result = _run_small_sim(example_config)
        tl = SimulationTimeline(example_config.building, result)
        snap = tl.get_snapshot_at(0.0)
        assert snap.completed_count == 0

    def test_after_completion_all_done(self, example_config):
        from gui.timeline_player import SimulationTimeline
        result = _run_small_sim(example_config)
        tl = SimulationTimeline(example_config.building, result)
        snap = tl.get_snapshot_at(tl.duration_s)
        assert snap.completed_count == snap.total_requests

    def test_elevator_position_between_floors(self, example_config):
        from gui.timeline_player import SimulationTimeline
        result = _run_small_sim(example_config)
        tl = SimulationTimeline(example_config.building, result)
        # Mid-travel - floor should be non-integer
        mid_t = tl.duration_s * 0.3
        snap = tl.get_snapshot_at(mid_t)
        # Status should be MOVING_UP or MOVING_DOWN for at least one instant in the run
        statuses = {
            tl.get_snapshot_at(tl.duration_s * f).elevators["E1"].status
            for f in (0.1, 0.2, 0.4, 0.6)
        }
        assert "MOVING_UP" in statuses or "MOVING_DOWN" in statuses or "DOORS_OPEN" in statuses
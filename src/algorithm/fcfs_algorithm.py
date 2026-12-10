from algorithm.elevator_algorithm import ElevatorAlgorithm
from models.elevator import Elevator
from models.request import Request
from models.response import Response
from models.simulation_config import SimulationConfig


class FCFSAlgorithm(ElevatorAlgorithm):
    """
    First-Come, First-Served (FCFS) baseline allocation strategy.
    Each request is appended strictly as [src, dst] to the end of the chosen
    elevator's queue without reordering or mid-route pickups.
    """

    def __init__(self, config: SimulationConfig):
        super().__init__(config)

    @property
    def name(self) -> str:
        return "FCFS"

    def _estimate_queue_finish_time(self, elevator: Elevator, current_time: float) -> float:
        """Estimate the simulation timestamp when the elevator will finish its current queue."""
        state = self.states[elevator.id]
        sim_time = max(current_time, state.time_s)
        curr_floor = state.floor
        stop_overhead = self._stop_overhead(elevator)

        for target_floor in state.queue:
            sim_time += self._travel_time(elevator, curr_floor, target_floor)
            sim_time += stop_overhead
            curr_floor = target_floor

        return sim_time

    def allocate(self, request: Request) -> Response:
        eligible_elevators = self.get_eligible_elevators(request)
        if not eligible_elevators:
            raise ValueError(
                f"No eligible elevator found for request {request.request_id} "
                f"({request.src} -> {request.dst})"
            )

        best_elevator = min(
            eligible_elevators,
            key=lambda e: (
                self._estimate_queue_finish_time(e, request.time_s),
                self._travel_time(e, self.states[e.id].floor, request.src),
            ),
        )

        self.states[best_elevator.id].queue.extend([request.src, request.dst])

        response = Response(
            request_id=request.request_id,
            elevator_id=best_elevator.id,
        )
        self.validate_allocation(request, response)
        return response
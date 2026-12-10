import math
from abc import ABC, abstractmethod
from models.elevator import Elevator
from models.elevator_state import ElevatorState
from models.request import Request
from models.response import Response
from models.simulation_config import SimulationConfig


class ElevatorAlgorithm(ABC):
    """
    Abstract base interface (Strategy Pattern) for all elevator allocation algorithms.
    Both the simulator and the ESP32 transport layer interact solely with this interface.
    """

    def __init__(self, config: SimulationConfig):
        self.config = config
        self.elevators: dict[str, Elevator] = {
            e.id: e for e in config.building.elevators
        }
        self.states: dict[str, ElevatorState] = {
            e.id: ElevatorState(
                elevator_id=e.id,
                time_s=0.0,
                floor=e.initial_floor,
                queue=[],
                persons=0,
                load_kg=0.0,
            )
            for e in config.building.elevators
        }

    @staticmethod
    def _travel_time(elevator: Elevator, from_floor: int, to_floor: int) -> float:
        """Compute net travel time between two floors using trapezoidal/triangular kinematics."""
        distance = abs(to_floor - from_floor)
        if distance == 0:
            return 0.0

        v_max = elevator.max_speed_floors_per_s
        acc = elevator.acceleration_floors_per_s2
        ramp_distance = (v_max ** 2) / acc

        if distance >= ramp_distance:
            return (distance / v_max) + (v_max / acc)

        return 2.0 * math.sqrt(distance / acc)

    @staticmethod
    def _stop_overhead(elevator: Elevator) -> float:
        """Compute deterministic expected stop overhead S_e = t_open + E[B] + t_close."""
        return (
            elevator.door_open_s
            + elevator.boarding_time_s.mean
            + elevator.door_close_s
        )

    def get_eligible_elevators(self, request: Request) -> list[Elevator]:
        """Return only elevators that serve both the request's origin and destination floors."""
        return self.config.building.get_eligible_elevators(request.src, request.dst)

    def update_state(self, state: ElevatorState) -> None:
        """Synchronize the internal elevator state from a simulator or ESP32 report."""
        if state.elevator_id not in self.elevators:
            raise ValueError(f"Unknown elevator_id in state update: '{state.elevator_id}'")
        self.states[state.elevator_id] = state

    def validate_allocation(self, request: Request, response: Response) -> None:
        """Enforce that the allocated elevator can legally serve both src and dst."""
        elevator = self.elevators.get(response.elevator_id)
        if elevator is None:
            raise ValueError(f"Allocated unknown elevator '{response.elevator_id}'")
        if not elevator.check_floor(request.src, request.dst):
            raise ValueError(
                f"Elevator '{elevator.id}' cannot serve route {request.src} -> {request.dst}"
            )

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique strategy name used for logging and benchmark comparisons."""
        pass

    @abstractmethod
    def allocate(self, request: Request) -> Response:
        """Assign an eligible elevator to an incoming real-time request."""
        pass
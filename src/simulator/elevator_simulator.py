from dataclasses import dataclass, field
import heapq
import math
import random
from typing import Optional
from algorithm.elevator_algorithm import ElevatorAlgorithm
from models.elevator import Elevator
from models.elevator_state import ElevatorState
from models.request import Request
from models.simulation_config import SimulationConfig
from simulator.simulation_models import (
    PassengerMetrics,
    SimulationLogEntry,
    SimulationMetrics,
    SimulationResult,
)


@dataclass
class _SimPassenger:
    """Internal runtime passenger tracked by the physics simulator."""

    request: Request
    elevator_id: str
    weight_kg: float
    metrics: PassengerMetrics
    boarded: bool = False
    completed: bool = False


@dataclass
class _ElevatorRuntime:
    """Internal runtime kinematics and occupancy state for a single elevator."""

    elevator: Elevator
    floor: int
    status: str = "IDLE"  # "IDLE", "MOVING", "DWELLING"
    action_id: int = 0
    move_start_floor: int = 0
    move_target_floor: int = 0
    move_start_time_s: float = 0.0
    move_end_time_s: float = 0.0
    waiting_passengers: list[_SimPassenger] = field(default_factory=list)
    onboard_passengers: list[_SimPassenger] = field(default_factory=list)
    total_stops: int = 0
    total_floors_traveled: int = 0

    @property
    def persons(self) -> int:
        return len(self.onboard_passengers)

    @property
    def load_kg(self) -> float:
        return sum(p.weight_kg for p in self.onboard_passengers)


class ElevatorSimulator:
    """
    Discrete-Event Simulation (DES) engine for multi-elevator buildings.
    Interacts solely with the ElevatorAlgorithm Strategy interface so local algorithms
    and remote ESP32 controllers can be simulated identically.
    """

    DEFAULT_PASSENGER_WEIGHT_KG = 75.0
    _EVT_ARRIVAL = 0
    _EVT_DOOR_READY = 1
    _EVT_REQUEST = 2

    def __init__(self, config: SimulationConfig, algorithm: ElevatorAlgorithm):
        self.config = config
        self.algorithm = algorithm
        seed = getattr(config, "seed", 42)
        self._rng = random.Random(seed)

        self._runtimes: dict[str, _ElevatorRuntime] = {
            e.id: _ElevatorRuntime(
                elevator=e,
                floor=e.initial_floor,
                move_start_floor=e.initial_floor,
                move_target_floor=e.initial_floor,
            )
            for e in config.building.elevators
        }
        self._event_heap: list[tuple[float, int, int, str, int, Optional[Request]]] = []
        self._seq = 0
        self._log: list[SimulationLogEntry] = []
        self._all_passengers: list[_SimPassenger] = []

    def _push_event(
        self,
        time_s: float,
        event_type: int,
        elevator_id: str = "",
        action_id: int = 0,
        request: Optional[Request] = None,
    ) -> None:
        self._seq += 1
        heapq.heappush(
            self._event_heap,
            (time_s, event_type, self._seq, elevator_id, action_id, request),
        )

    def _sample_boarding_time(self, elevator: Elevator) -> float:
        """Sample stochastic boarding/alighting duration from elevator's DistributionSpec."""
        spec = elevator.boarding_time_s
        dist = getattr(spec, "dist", "normal").lower()
        mean = float(spec.mean)
        std = float(getattr(spec, "std", 0.0))
        low = float(getattr(spec, "min", 0.0))
        high = float(getattr(spec, "max", max(low, mean * 3.0)))

        if dist in ("fixed", "constant") or std <= 0.0:
            val = mean
        elif dist == "uniform":
            val = self._rng.uniform(low, high)
        elif dist == "exponential":
            val = self._rng.expovariate(1.0 / max(mean, 1e-6))
        else:
            val = self._rng.gauss(mean, std)

        return max(low, min(high, val))

    def _estimate_in_transit_floor(self, rt: _ElevatorRuntime, now_s: float) -> int:
        """Estimate current integer floor if an elevator's queue changes mid-flight."""
        duration = rt.move_end_time_s - rt.move_start_time_s
        if duration <= 0.0 or now_s <= rt.move_start_time_s:
            return rt.move_start_floor
        if now_s >= rt.move_end_time_s:
            return rt.move_target_floor

        fraction = (now_s - rt.move_start_time_s) / duration
        delta = rt.move_target_floor - rt.move_start_floor
        if delta > 0:
            return rt.move_start_floor + int(math.floor(delta * fraction))
        return rt.move_start_floor - int(math.floor(abs(delta) * fraction))

    def _sync_moving_elevators(self, now_s: float) -> None:
        """Report current estimated floor of any in-transit elevator before allocation."""
        for elev_id, rt in self._runtimes.items():
            if rt.status == "MOVING":
                est_floor = self._estimate_in_transit_floor(rt, now_s)
                if est_floor != rt.floor:
                    rt.total_floors_traveled += abs(est_floor - rt.floor)
                    rt.floor = est_floor
                self.algorithm.update_state(
                    ElevatorState(
                        elevator_id=elev_id,
                        time_s=now_s,
                        floor=rt.floor,
                        queue=list(self.algorithm.states[elev_id].queue),
                        persons=rt.persons,
                        load_kg=rt.load_kg,
                    )
                )

    def _dispatch_next_move(self, elevator_id: str, now_s: float) -> None:
        """Start moving the elevator toward the head of its algorithm queue if idle."""
        rt = self._runtimes[elevator_id]
        queue = self.algorithm.states[elevator_id].queue
        if not queue:
            rt.status = "IDLE"
            return

        target_floor = queue[0]
        travel_s = ElevatorAlgorithm._travel_time(rt.elevator, rt.floor, target_floor)

        rt.action_id += 1
        rt.status = "MOVING"
        rt.move_start_floor = rt.floor
        rt.move_target_floor = target_floor
        rt.move_start_time_s = now_s
        rt.move_end_time_s = now_s + travel_s

        self._push_event(
            time_s=rt.move_end_time_s,
            event_type=self._EVT_ARRIVAL,
            elevator_id=elevator_id,
            action_id=rt.action_id,
        )

    def _handle_request(self, request: Request, now_s: float) -> None:
        self._sync_moving_elevators(now_s)
        response = self.algorithm.allocate(request)
        elev_id = response.elevator_id
        rt = self._runtimes[elev_id]

        weight_kg = float(getattr(request, "weight_kg", None) or self.DEFAULT_PASSENGER_WEIGHT_KG)
        p_metrics = PassengerMetrics(
            request_id=request.request_id,
            elevator_id=elev_id,
            src=request.src,
            dst=request.dst,
            request_time_s=request.time_s,
            allocation_time_s=now_s,
        )
        sim_p = _SimPassenger(
            request=request,
            elevator_id=elev_id,
            weight_kg=weight_kg,
            metrics=p_metrics,
        )
        rt.waiting_passengers.append(sim_p)
        self._all_passengers.append(sim_p)

        self._log.append(
            SimulationLogEntry(
                time_s=now_s,
                event_type="ALLOCATION",
                request_id=request.request_id,
                elevator_id=elev_id,
                floor=None,
                src=request.src,
                dst=request.dst,
            )
        )

        algo_queue = self.algorithm.states[elev_id].queue
        if rt.status == "IDLE":
            self._dispatch_next_move(elev_id, now_s)
        elif (
            rt.status == "MOVING"
            and now_s < rt.move_end_time_s
            and algo_queue
            and algo_queue[0] != rt.move_target_floor
        ):
            self._dispatch_next_move(elev_id, now_s)

    def _handle_arrival(self, elevator_id: str, action_id: int, now_s: float) -> None:
        rt = self._runtimes[elevator_id]
        if rt.status != "MOVING" or rt.action_id != action_id:
            return

        arrived_floor = rt.move_target_floor
        rt.total_floors_traveled += abs(arrived_floor - rt.floor)
        rt.floor = arrived_floor
        rt.total_stops += 1

        served_request_ids: list[str] = []
        boarded_request_ids: list[str] = []

        # 1. Alight passengers whose destination is arrived_floor
        remaining_onboard: list[_SimPassenger] = []
        for p in rt.onboard_passengers:
            if p.request.dst == arrived_floor:
                p.completed = True
                p.metrics.dropoff_time_s = now_s
                served_request_ids.append(p.request.request_id)
            else:
                remaining_onboard.append(p)
        rt.onboard_passengers = remaining_onboard

        # 2. Board waiting passengers at arrived_floor within physical capacity limits
        still_waiting: list[_SimPassenger] = []
        for p in rt.waiting_passengers:
            if (
                p.request.src == arrived_floor
                and rt.persons + 1 <= rt.elevator.max_persons
                and rt.load_kg + p.weight_kg <= rt.elevator.max_weight_kg
            ):
                p.boarded = True
                p.metrics.pickup_time_s = now_s
                rt.onboard_passengers.append(p)
                served_request_ids.append(p.request.request_id)
                boarded_request_ids.append(p.request.request_id)
            else:
                still_waiting.append(p)
        rt.waiting_passengers = still_waiting

        # 3. Record STOP event(s) for output CSV & GUI playback
        if served_request_ids:
            for req_id in served_request_ids:
                self._log.append(
                    SimulationLogEntry(
                        time_s=now_s,
                        event_type="STOP",
                        request_id=req_id,
                        elevator_id=elevator_id,
                        floor=arrived_floor,
                        src=None,
                        dst=None,
                        persons_after=rt.persons,
                        load_kg_after=rt.load_kg,
                    )
                )
        else:
            self._log.append(
                SimulationLogEntry(
                    time_s=now_s,
                    event_type="STOP",
                    request_id="",
                    elevator_id=elevator_id,
                    floor=arrived_floor,
                    src=None,
                    dst=None,
                    persons_after=rt.persons,
                    load_kg_after=rt.load_kg,
                )
            )

        # 4. Compute door & boarding dwell time and synchronize algorithm state
        boarding_s = self._sample_boarding_time(rt.elevator)
        dwell_s = rt.elevator.door_open_s + boarding_s + rt.elevator.door_close_s
        ready_time_s = now_s + dwell_s

        current_queue = list(self.algorithm.states[elevator_id].queue)
        if current_queue and current_queue[0] == arrived_floor:
            current_queue.pop(0)

        self.algorithm.update_state(
            ElevatorState(
                elevator_id=elevator_id,
                time_s=ready_time_s,
                floor=arrived_floor,
                queue=current_queue,
                persons=rt.persons,
                load_kg=rt.load_kg,
                boarded_request_ids=boarded_request_ids,
            )
        )

        rt.action_id += 1
        rt.status = "DWELLING"
        self._push_event(
            time_s=ready_time_s,
            event_type=self._EVT_DOOR_READY,
            elevator_id=elevator_id,
            action_id=rt.action_id,
        )

    def _handle_door_ready(self, elevator_id: str, action_id: int, now_s: float) -> None:
        rt = self._runtimes[elevator_id]
        if rt.status != "DWELLING" or rt.action_id != action_id:
            return
        self._dispatch_next_move(elevator_id, now_s)

    def _compute_metrics(self, end_time_s: float) -> SimulationMetrics:
        completed = [p.metrics for p in self._all_passengers if p.completed]
        n = len(completed)

        if n == 0:
            avg_wait = max_wait = std_wait = 0.0
            avg_ride = avg_total = std_total = max_total = 0.0
        else:
            waits = [m.wait_time_s for m in completed if m.wait_time_s is not None]
            rides = [m.ride_time_s for m in completed if m.ride_time_s is not None]
            totals = [m.total_time_s for m in completed if m.total_time_s is not None]

            avg_wait = sum(waits) / len(waits)
            max_wait = max(waits)
            std_wait = math.sqrt(sum((w - avg_wait) ** 2 for w in waits) / len(waits))

            avg_ride = sum(rides) / len(rides)
            avg_total = sum(totals) / len(totals)
            max_total = max(totals)
            std_total = math.sqrt(sum((d - avg_total) ** 2 for d in totals) / len(totals))

        total_stops = sum(rt.total_stops for rt in self._runtimes.values())
        total_floors = sum(rt.total_floors_traveled for rt in self._runtimes.values())

        return SimulationMetrics(
            algorithm_name=self.algorithm.name,
            total_requests=len(self._all_passengers),
            completed_requests=n,
            avg_wait_time_s=avg_wait,
            max_wait_time_s=max_wait,
            std_wait_time_s=std_wait,
            avg_ride_time_s=avg_ride,
            avg_total_time_s=avg_total,
            std_total_time_s=std_total,
            max_total_time_s=max_total,
            total_stops=total_stops,
            total_floors_traveled=total_floors,
            simulation_duration_s=end_time_s,
            tier2_relaxations=getattr(self.algorithm, "tier2_relaxations", 0),
            tier3_relaxations=getattr(self.algorithm, "tier3_relaxations", 0),
        )

    def run(self, requests: list[Request]) -> SimulationResult:
        """Execute the full discrete-event simulation for the given request list."""
        for req in sorted(requests, key=lambda r: r.time_s):
            self._push_event(time_s=req.time_s, event_type=self._EVT_REQUEST, request=req)

        last_time_s = 0.0
        while self._event_heap:
            now_s, event_type, _, elevator_id, action_id, req = heapq.heappop(self._event_heap)
            last_time_s = now_s

            if event_type == self._EVT_ARRIVAL:
                self._handle_arrival(elevator_id, action_id, now_s)
            elif event_type == self._EVT_DOOR_READY:
                self._handle_door_ready(elevator_id, action_id, now_s)
            elif event_type == self._EVT_REQUEST:
                assert req is not None
                self._handle_request(req, now_s)

        metrics = self._compute_metrics(last_time_s)
        return SimulationResult(
            building_name=self.config.building.name,
            algorithm_name=self.algorithm.name,
            metrics=metrics,
            passenger_metrics=[p.metrics for p in self._all_passengers],
            event_log=self._log,
        )
from dataclasses import dataclass, field
from typing import Optional
from algorithm.elevator_algorithm import ElevatorAlgorithm
from models.building import Building
from models.elevator import Elevator
from simulator.simulation_models import SimulationResult


@dataclass
class PassengerVisual:
    """Visual representation of a passenger in a hallway or inside an elevator cabin."""

    request_id: str
    elevator_id: str
    src: int
    dst: int
    waited_s: float


@dataclass
class ElevatorSnapshot:
    """Visual state of a single elevator at a specific playback timestamp."""

    elevator_id: str
    current_floor: float
    status: str  # "IDLE", "MOVING_UP", "MOVING_DOWN", "DOORS_OPEN"
    persons: int
    max_persons: int
    load_kg: float
    max_weight_kg: float
    target_floor: Optional[int] = None


@dataclass
class BuildingSnapshot:
    """Complete visual snapshot of one building instance at timestamp t."""

    time_s: float
    elevators: dict[str, ElevatorSnapshot]
    waiting_by_floor: dict[int, list[PassengerVisual]]
    onboard_by_elevator: dict[str, list[PassengerVisual]]
    completed_count: int
    total_requests: int
    live_avg_wait_s: float
    stops_so_far: int


@dataclass
class _GroupedStop:
    """Physical elevator stop aggregating simultaneous boarding/alighting events."""

    arrival_time_s: float
    floor: int
    persons_after: int
    load_kg_after: float


class SimulationTimeline:
    """
    Reconstructs continuous elevator positions, onboard riders, and hallway queues
    at any playback timestamp t from a SimulationResult.
    """

    def __init__(self, building: Building, result: SimulationResult):
        self.building = building
        self.result = result
        self.sorted_floors: list[int] = sorted(building.floors)
        self.duration_s: float = max(
            result.metrics.simulation_duration_s,
            max((e.time_s for e in result.event_log), default=1.0),
            1.0,
        )
        self._stops_by_elevator: dict[str, list[_GroupedStop]] = self._build_grouped_stops()

    def _build_grouped_stops(self) -> dict[str, list[_GroupedStop]]:
        grouped: dict[str, list[_GroupedStop]] = {e.id: [] for e in self.building.elevators}

        for entry in self.result.event_log:
            if entry.event_type != "STOP" or entry.floor is None:
                continue
            stops = grouped.setdefault(entry.elevator_id, [])
            persons = entry.persons_after if entry.persons_after is not None else 0
            load_kg = entry.load_kg_after if entry.load_kg_after is not None else 0.0

            if (
                stops
                and abs(stops[-1].arrival_time_s - entry.time_s) < 1e-4
                and stops[-1].floor == entry.floor
            ):
                stops[-1].persons_after = persons
                stops[-1].load_kg_after = load_kg
            else:
                stops.append(
                    _GroupedStop(
                        arrival_time_s=entry.time_s,
                        floor=entry.floor,
                        persons_after=persons,
                        load_kg_after=load_kg,
                    )
                )
        return grouped

    def _reconstruct_elevator_at(self, elevator: Elevator, t: float) -> ElevatorSnapshot:
        stops = self._stops_by_elevator.get(elevator.id, [])
        if not stops:
            return ElevatorSnapshot(
                elevator_id=elevator.id,
                current_floor=float(elevator.initial_floor),
                status="IDLE",
                persons=0,
                max_persons=elevator.max_persons,
                load_kg=0.0,
                max_weight_kg=elevator.max_weight_kg,
                target_floor=None,
            )

        mean_dwell = (
            elevator.door_open_s
            + elevator.boarding_time_s.mean
            + elevator.door_close_s
        )

        anchors: list[tuple[float, float, int, int, float]] = [
            (0.0, 0.0, elevator.initial_floor, 0, 0.0)
        ]
        for idx, st in enumerate(stops):
            next_arr = (
                stops[idx + 1].arrival_time_s
                if idx + 1 < len(stops)
                else self.duration_s + mean_dwell
            )
            depart_t = min(st.arrival_time_s + mean_dwell, next_arr)
            anchors.append(
                (st.arrival_time_s, depart_t, st.floor, st.persons_after, st.load_kg_after)
            )

        if t < anchors[1][0]:
            _, _, prev_floor, prev_persons, prev_load = anchors[0]
            next_arr, _, next_floor, _, _ = anchors[1]
            if next_floor == prev_floor:
                return ElevatorSnapshot(
                    elevator_id=elevator.id,
                    current_floor=float(prev_floor),
                    status="IDLE",
                    persons=prev_persons,
                    max_persons=elevator.max_persons,
                    load_kg=prev_load,
                    max_weight_kg=elevator.max_weight_kg,
                    target_floor=None,
                )

            travel_s = ElevatorAlgorithm._travel_time(elevator, prev_floor, next_floor)
            move_start = max(0.0, next_arr - travel_s)
            if t < move_start:
                return ElevatorSnapshot(
                    elevator_id=elevator.id,
                    current_floor=float(prev_floor),
                    status="IDLE",
                    persons=prev_persons,
                    max_persons=elevator.max_persons,
                    load_kg=prev_load,
                    max_weight_kg=elevator.max_weight_kg,
                    target_floor=next_floor,
                )
            frac = max(0.0, min(1.0, (t - move_start) / max(next_arr - move_start, 1e-6)))
            curr_f = prev_floor + (next_floor - prev_floor) * frac
            status = "MOVING_UP" if next_floor > prev_floor else "MOVING_DOWN"
            return ElevatorSnapshot(
                elevator_id=elevator.id,
                current_floor=curr_f,
                status=status,
                persons=prev_persons,
                max_persons=elevator.max_persons,
                load_kg=prev_load,
                max_weight_kg=elevator.max_weight_kg,
                target_floor=next_floor,
            )

        for k in range(1, len(anchors)):
            arr_k, dep_k, floor_k, persons_k, load_k = anchors[k]
            if arr_k <= t <= dep_k:
                return ElevatorSnapshot(
                    elevator_id=elevator.id,
                    current_floor=float(floor_k),
                    status="DOORS_OPEN",
                    persons=persons_k,
                    max_persons=elevator.max_persons,
                    load_kg=load_k,
                    max_weight_kg=elevator.max_weight_kg,
                    target_floor=anchors[k + 1][2] if k + 1 < len(anchors) else None,
                )

            if k + 1 < len(anchors):
                arr_next, _, floor_next, _, _ = anchors[k + 1]
                if dep_k < t < arr_next:
                    if floor_next == floor_k:
                        return ElevatorSnapshot(
                            elevator_id=elevator.id,
                            current_floor=float(floor_k),
                            status="IDLE",
                            persons=persons_k,
                            max_persons=elevator.max_persons,
                            load_kg=load_k,
                            max_weight_kg=elevator.max_weight_kg,
                            target_floor=None,
                        )
                    travel_s = ElevatorAlgorithm._travel_time(elevator, floor_k, floor_next)
                    move_start = max(dep_k, arr_next - travel_s)
                    if t < move_start:
                        return ElevatorSnapshot(
                            elevator_id=elevator.id,
                            current_floor=float(floor_k),
                            status="IDLE",
                            persons=persons_k,
                            max_persons=elevator.max_persons,
                            load_kg=load_k,
                            max_weight_kg=elevator.max_weight_kg,
                            target_floor=floor_next,
                        )
                    frac = max(0.0, min(1.0, (t - move_start) / max(arr_next - move_start, 1e-6)))
                    curr_f = floor_k + (floor_next - floor_k) * frac
                    status = "MOVING_UP" if floor_next > floor_k else "MOVING_DOWN"
                    return ElevatorSnapshot(
                        elevator_id=elevator.id,
                        current_floor=curr_f,
                        status=status,
                        persons=persons_k,
                        max_persons=elevator.max_persons,
                        load_kg=load_k,
                        max_weight_kg=elevator.max_weight_kg,
                        target_floor=floor_next,
                    )

        _, _, last_floor, last_persons, last_load = anchors[-1]
        return ElevatorSnapshot(
            elevator_id=elevator.id,
            current_floor=float(last_floor),
            status="IDLE",
            persons=last_persons,
            max_persons=elevator.max_persons,
            load_kg=last_load,
            max_weight_kg=elevator.max_weight_kg,
            target_floor=None,
        )

    def get_snapshot_at(self, time_s: float) -> BuildingSnapshot:
        """Compute full visual building state at timestamp time_s."""
        t = max(0.0, min(self.duration_s, time_s))

        elev_snaps = {
            e.id: self._reconstruct_elevator_at(e, t)
            for e in self.building.elevators
        }

        waiting_by_floor: dict[int, list[PassengerVisual]] = {f: [] for f in self.sorted_floors}
        onboard_by_elevator: dict[str, list[PassengerVisual]] = {
            e.id: [] for e in self.building.elevators
        }
        completed_count = 0
        wait_samples: list[float] = []

        for pm in self.result.passenger_metrics:
            if pm.dropoff_time_s is not None and t >= pm.dropoff_time_s:
                completed_count += 1
                if pm.wait_time_s is not None:
                    wait_samples.append(pm.wait_time_s)
            elif pm.pickup_time_s is not None and pm.pickup_time_s <= t:
                if pm.wait_time_s is not None:
                    wait_samples.append(pm.wait_time_s)
                onboard_by_elevator.setdefault(pm.elevator_id, []).append(
                    PassengerVisual(
                        request_id=pm.request_id,
                        elevator_id=pm.elevator_id,
                        src=pm.src,
                        dst=pm.dst,
                        waited_s=pm.wait_time_s or 0.0,
                    )
                )
            elif pm.request_time_s <= t:
                waited = t - pm.request_time_s
                wait_samples.append(waited)
                waiting_by_floor.setdefault(pm.src, []).append(
                    PassengerVisual(
                        request_id=pm.request_id,
                        elevator_id=pm.elevator_id,
                        src=pm.src,
                        dst=pm.dst,
                        waited_s=waited,
                    )
                )

        stops_so_far = sum(
            1
            for stops in self._stops_by_elevator.values()
            for st in stops
            if st.arrival_time_s <= t
        )
        live_avg_wait = (sum(wait_samples) / len(wait_samples)) if wait_samples else 0.0

        return BuildingSnapshot(
            time_s=t,
            elevators=elev_snaps,
            waiting_by_floor=waiting_by_floor,
            onboard_by_elevator=onboard_by_elevator,
            completed_count=completed_count,
            total_requests=len(self.result.passenger_metrics),
            live_avg_wait_s=live_avg_wait,
            stops_so_far=stops_so_far,
        )
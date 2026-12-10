from dataclasses import dataclass
import math
from typing import Optional
from algorithm.elevator_algorithm import ElevatorAlgorithm
from models.elevator import Elevator
from models.elevator_state import ElevatorState
from models.request import Request
from models.response import Response
from models.simulation_config import SimulationConfig


@dataclass
class _PassengerRecord:
    """Internal tracking record for an active passenger assigned to an elevator."""

    request_id: str
    src: int
    dst: int
    request_time_s: float
    weight_kg: float
    picked_up: bool = False
    pickup_time_s: Optional[float] = None
    src_stop_idx: Optional[int] = None
    dst_stop_idx: Optional[int] = None


class SmartDDAlgorithm(ElevatorAlgorithm):
    """
    Smart Destination Dispatch (SmartDD) allocation strategy.

    Minimizes J(x) = alpha * mu_W + beta * mu_R + gamma * sigma_D subject to:
      1. Route eligibility (src and dst served by elevator)
      2. Causal stop ordering (pickup strictly before dropoff)
      3. Inviolable physical capacity bounds (max_persons and max_weight_kg at every stop)
      4. Tier-1: Hard Rawlsian max-wait SLA (W_k <= max_wait_s) + Committed Direction
      5. Tier-2: Relax max_wait_s under heavy load while keeping Committed Direction
      6. Tier-3: Relax Committed Direction if mixed-direction onboard states leave no choice
      7. Deterministic lexicographic tie-breaking: (J(x), len(queue), elevator_id, i, j)
    """

    DEFAULT_PASSENGER_WEIGHT_KG = 75.0

    def __init__(
        self,
        config: SimulationConfig,
        alpha: float = 2.0,
        beta: float = 1.0,
        gamma: float = 1.0,
        max_wait_s: float = 120.0,
    ):
        super().__init__(config)
        if alpha < 0 or beta < 0 or gamma < 0:
            raise ValueError("Objective weights alpha, beta, gamma must be non-negative")
        if max_wait_s <= 0:
            raise ValueError("max_wait_s must be positive")

        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
        self.max_wait_s = max_wait_s

        # Telemetry counters for benchmark reporting (Assignment Requirement #12)
        self.tier2_relaxations: int = 0
        self.tier3_relaxations: int = 0

        # Active passengers per elevator_id (both waiting and onboard)
        self._passengers: dict[str, list[_PassengerRecord]] = {
            e.id: [] for e in config.building.elevators
        }

    @property
    def name(self) -> str:
        return "SmartDD"

    @staticmethod
    def _build_position_map(queue: list[int]) -> dict[int, list[int]]:
        """Map each floor to its ordered list of indices in the queue in O(m)."""
        positions: dict[int, list[int]] = {}
        for idx, floor in enumerate(queue):
            positions.setdefault(floor, []).append(idx)
        return positions

    @staticmethod
    def _direction_profile(start_floor: int, stops: list[int]) -> tuple[int, int]:
        """Return (first_nonzero_direction, number_of_direction_reversals) along stops."""
        first_dir = 0
        prev_dir = 0
        reversals = 0
        prev_floor = start_floor

        for floor in stops:
            delta = floor - prev_floor
            if delta != 0:
                step_dir = 1 if delta > 0 else -1
                if first_dir == 0:
                    first_dir = step_dir
                elif step_dir != prev_dir:
                    reversals += 1
                prev_dir = step_dir
            prev_floor = floor

        return first_dir, reversals

    def _resolve_existing_passenger_indices(
        self,
        base_queue: list[int],
        passengers: list[_PassengerRecord],
    ) -> list[tuple[_PassengerRecord, Optional[int], int]]:
        """Resolve (passenger, base_src_idx, base_dst_idx) once per elevator in O(m + N)."""
        m = len(base_queue)
        pos_map = self._build_position_map(base_queue)
        resolved: list[tuple[_PassengerRecord, Optional[int], int]] = []

        for p in passengers:
            if p.picked_up:
                if (
                    p.dst_stop_idx is not None
                    and 0 <= p.dst_stop_idx < m
                    and base_queue[p.dst_stop_idx] == p.dst
                ):
                    dst_idx = p.dst_stop_idx
                else:
                    dst_positions = pos_map.get(p.dst, [])
                    if not dst_positions:
                        raise RuntimeError(
                            f"Inconsistent state: onboard passenger {p.request_id} destination "
                            f"{p.dst} missing from queue {base_queue}"
                        )
                    dst_idx = dst_positions[0]
                resolved.append((p, None, dst_idx))
            else:
                if (
                    p.src_stop_idx is not None
                    and p.dst_stop_idx is not None
                    and 0 <= p.src_stop_idx < p.dst_stop_idx < m
                    and base_queue[p.src_stop_idx] == p.src
                    and base_queue[p.dst_stop_idx] == p.dst
                ):
                    src_idx = p.src_stop_idx
                    dst_idx = p.dst_stop_idx
                else:
                    src_positions = pos_map.get(p.src, [])
                    if not src_positions:
                        raise RuntimeError(
                            f"Inconsistent state: waiting passenger {p.request_id} origin "
                            f"{p.src} missing from queue {base_queue}"
                        )
                    src_idx = src_positions[0]
                    dst_positions = [idx for idx in pos_map.get(p.dst, []) if idx > src_idx]
                    if not dst_positions:
                        raise RuntimeError(
                            f"Inconsistent state: waiting passenger {p.request_id} destination "
                            f"{p.dst} missing after origin in queue {base_queue}"
                        )
                    dst_idx = dst_positions[0]
                resolved.append((p, src_idx, dst_idx))

        return resolved

    @staticmethod
    def _build_candidate_and_mapping(
        base_queue: list[int],
        src: int,
        dst: int,
        i: int,
        j: int,
    ) -> tuple[list[int], list[int], int, int]:
        """
        Insert src at index i and dst at index j (0 <= i < j <= len(base_queue) + 1),
        collapse consecutive duplicate floors in O(m), and return:
          (candidate_queue, orig_to_cand_idx, new_src_cand_idx, new_dst_cand_idx)
        """
        m = len(base_queue)
        tagged: list[tuple[int, str, int]] = [
            (floor, "orig", orig_idx) for orig_idx, floor in enumerate(base_queue)
        ]
        tagged.insert(i, (src, "new_src", -1))
        tagged.insert(j, (dst, "new_dst", -1))

        candidate_queue: list[int] = []
        orig_to_cand = [0] * m
        new_src_cand_idx = -1
        new_dst_cand_idx = -1

        for floor, tag, orig_idx in tagged:
            if not candidate_queue or floor != candidate_queue[-1]:
                candidate_queue.append(floor)
            cand_idx = len(candidate_queue) - 1

            if tag == "orig":
                orig_to_cand[orig_idx] = cand_idx
            elif tag == "new_src":
                new_src_cand_idx = cand_idx
            else:
                new_dst_cand_idx = cand_idx

        return candidate_queue, orig_to_cand, new_src_cand_idx, new_dst_cand_idx

    def _evaluate_candidate(
        self,
        elevator: Elevator,
        candidate_queue: list[int],
        mapped_stops: list[tuple[_PassengerRecord, Optional[int], int]],
        current_time: float,
        enforce_max_wait: bool = True,
        enforce_direction: bool = True,
    ) -> float:
        """
        Evaluate J(x) for a candidate queue in strictly O(m + N) time.
        Returns float('inf') if any active constraint is violated.
        """
        state = self.states[elevator.id]
        base_queue = state.queue

        # Constraint 5: Do not introduce new direction reversals while onboard passengers are inside
        onboard_entries = [m for m in mapped_stops if m[0].picked_up]
        if enforce_direction and onboard_entries and base_queue:
            base_first_dir, base_reversals = self._direction_profile(state.floor, base_queue)
            if base_first_dir != 0:
                last_onboard_drop_idx = max(m[2] for m in onboard_entries)
                cand_prefix = candidate_queue[: last_onboard_drop_idx + 1]
                cand_first_dir, cand_reversals = self._direction_profile(state.floor, cand_prefix)
                if cand_first_dir != base_first_dir or cand_reversals > base_reversals:
                    return float("inf")

        # Constraint 3: Inviolable physical capacity (persons & weight_kg) at every stop
        cand_len = len(candidate_queue)
        delta_persons = [0] * cand_len
        delta_weight = [0.0] * cand_len

        curr_persons = 0
        curr_weight = 0.0
        for p, src_idx, dst_idx in mapped_stops:
            if p.picked_up:
                curr_persons += 1
                curr_weight += p.weight_kg
            else:
                assert src_idx is not None
                delta_persons[src_idx] += 1
                delta_weight[src_idx] += p.weight_kg
            delta_persons[dst_idx] -= 1
            delta_weight[dst_idx] -= p.weight_kg

        if curr_persons > elevator.max_persons or curr_weight > elevator.max_weight_kg:
            return float("inf")

        for r in range(cand_len):
            curr_persons += delta_persons[r]
            curr_weight += delta_weight[r]
            if curr_persons > elevator.max_persons or curr_weight > elevator.max_weight_kg:
                return float("inf")

        # Prefix-sum arrival times T_e[0 .. m'-1] in O(m')
        sim_time = max(current_time, state.time_s)
        curr_floor = state.floor
        stop_overhead = self._stop_overhead(elevator)
        arrival_times: list[float] = [0.0] * cand_len

        for r, target_floor in enumerate(candidate_queue):
            sim_time += self._travel_time(elevator, curr_floor, target_floor)
            arrival_times[r] = sim_time
            sim_time += stop_overhead
            curr_floor = target_floor

        # Compute W_k, R_k, D_k for all N passengers in O(N)
        n = len(mapped_stops)
        sum_w = 0.0
        sum_r = 0.0
        total_times = [0.0] * n

        for idx, (p, src_idx, dst_idx) in enumerate(mapped_stops):
            if p.picked_up:
                pickup_t = p.pickup_time_s if p.pickup_time_s is not None else p.request_time_s
                w_k = max(0.0, pickup_t - p.request_time_s)
                r_k = max(0.0, arrival_times[dst_idx] - pickup_t)
            else:
                assert src_idx is not None
                pickup_t = arrival_times[src_idx]
                w_k = max(0.0, pickup_t - p.request_time_s)
                if enforce_max_wait and w_k > self.max_wait_s:
                    return float("inf")
                r_k = max(0.0, arrival_times[dst_idx] - pickup_t)

            sum_w += w_k
            sum_r += r_k
            total_times[idx] = w_k + r_k

        mu_w = sum_w / n
        mu_r = sum_r / n
        mu_d = mu_w + mu_r
        variance_d = sum((d_k - mu_d) ** 2 for d_k in total_times) / n
        sigma_d = math.sqrt(max(0.0, variance_d))

        return (self.alpha * mu_w) + (self.beta * mu_r) + (self.gamma * sigma_d)

    def update_state(self, state: ElevatorState) -> None:
        """Synchronize elevator telemetry and transition waiting/onboard passenger records."""
        old_queue = self.states[state.elevator_id].queue if state.elevator_id in self.states else []
        super().update_state(state)

        new_queue = state.queue
        popped_count = len(old_queue) - len(new_queue)
        prefix_shifted = popped_count >= 0 and old_queue[popped_count:] == new_queue
        boarded_ids = set(state.boarded_request_ids) if state.boarded_request_ids is not None else None

        remaining_stops = set(new_queue)
        updated_passengers: list[_PassengerRecord] = []

        for p in self._passengers[state.elevator_id]:
            if prefix_shifted:
                if p.src_stop_idx is not None:
                    p.src_stop_idx -= popped_count
                if p.dst_stop_idx is not None:
                    p.dst_stop_idx -= popped_count

                if not p.picked_up:
                    if boarded_ids is not None:
                        # Explicit simulator boarding list prevents phantom passengers
                        if p.request_id in boarded_ids:
                            p.picked_up = True
                            p.pickup_time_s = state.time_s
                            p.src_stop_idx = None
                    elif p.src_stop_idx is not None and p.src_stop_idx < 0:
                        # Fallback heuristic when explicit boarding IDs are unavailable (e.g., ESP32)
                        p.picked_up = True
                        p.pickup_time_s = state.time_s
                        p.src_stop_idx = None

                if p.picked_up:
                    if p.dst_stop_idx is not None and p.dst_stop_idx >= 0:
                        updated_passengers.append(p)
                else:
                    updated_passengers.append(p)
            else:
                p.src_stop_idx = None
                p.dst_stop_idx = None
                if not p.picked_up:
                    if boarded_ids is not None:
                        if p.request_id in boarded_ids:
                            p.picked_up = True
                            p.pickup_time_s = state.time_s
                    elif state.floor == p.src or p.src not in remaining_stops:
                        p.picked_up = True
                        p.pickup_time_s = state.time_s

                if p.picked_up:
                    if p.dst in remaining_stops and state.floor != p.dst:
                        updated_passengers.append(p)
                else:
                    updated_passengers.append(p)

        self._passengers[state.elevator_id] = updated_passengers

    def _search_best_candidate(
        self,
        eligible_elevators: list[Elevator],
        new_passenger: _PassengerRecord,
        current_time: float,
        enforce_max_wait: bool,
        enforce_direction: bool,
    ) -> tuple[
        Optional[tuple[float, int, str, int, int]],
        Optional[Elevator],
        Optional[list[int]],
        Optional[list[tuple[_PassengerRecord, Optional[int], int]]],
    ]:
        """Run exhaustive search over all valid (elevator, i, j) insertions."""
        best_score: Optional[tuple[float, int, str, int, int]] = None
        best_elevator: Optional[Elevator] = None
        best_queue: Optional[list[int]] = None
        best_mapped: Optional[list[tuple[_PassengerRecord, Optional[int], int]]] = None

        for elevator in eligible_elevators:
            base_queue = self.states[elevator.id].queue
            m = len(base_queue)
            existing_resolved = self._resolve_existing_passenger_indices(
                base_queue, self._passengers[elevator.id]
            )

            for i in range(m + 1):
                for j in range(i + 1, m + 2):
                    candidate_queue, orig_to_cand, new_src_idx, new_dst_idx = (
                        self._build_candidate_and_mapping(
                            base_queue, new_passenger.src, new_passenger.dst, i, j
                        )
                    )

                    mapped_stops: list[tuple[_PassengerRecord, Optional[int], int]] = [
                        (
                            p,
                            orig_to_cand[src_idx] if src_idx is not None else None,
                            orig_to_cand[dst_idx],
                        )
                        for p, src_idx, dst_idx in existing_resolved
                    ]
                    mapped_stops.append((new_passenger, new_src_idx, new_dst_idx))

                    cost = self._evaluate_candidate(
                        elevator=elevator,
                        candidate_queue=candidate_queue,
                        mapped_stops=mapped_stops,
                        current_time=current_time,
                        enforce_max_wait=enforce_max_wait,
                        enforce_direction=enforce_direction,
                    )
                    score = (cost, len(candidate_queue), elevator.id, i, j)
                    if best_score is None or score < best_score:
                        best_score = score
                        best_elevator = elevator
                        best_queue = candidate_queue
                        best_mapped = mapped_stops

        return best_score, best_elevator, best_queue, best_mapped

    def allocate(self, request: Request) -> Response:
        eligible_elevators = self.get_eligible_elevators(request)
        if not eligible_elevators:
            raise ValueError(
                f"No eligible elevator found for request {request.request_id} "
                f"({request.src} -> {request.dst})"
            )

        weight_kg = getattr(request, "weight_kg", None)
        if weight_kg is None:
            weight_kg = self.DEFAULT_PASSENGER_WEIGHT_KG

        new_passenger = _PassengerRecord(
            request_id=request.request_id,
            src=request.src,
            dst=request.dst,
            request_time_s=request.time_s,
            weight_kg=float(weight_kg),
        )

        # Tier 1: Enforce SLA max_wait_s, committed direction, and physical capacity
        best_score, best_elevator, best_queue, best_mapped = self._search_best_candidate(
            eligible_elevators=eligible_elevators,
            new_passenger=new_passenger,
            current_time=request.time_s,
            enforce_max_wait=True,
            enforce_direction=True,
        )

        # Tier 2: Relax max_wait_s SLA under heavy congestion while preserving direction & capacity
        if best_score is None or math.isinf(best_score[0]):
            self.tier2_relaxations += 1
            best_score, best_elevator, best_queue, best_mapped = self._search_best_candidate(
                eligible_elevators=eligible_elevators,
                new_passenger=new_passenger,
                current_time=request.time_s,
                enforce_max_wait=False,
                enforce_direction=True,
            )

        # Tier 3: Relax committed direction if mixed-direction onboard states block all insertions
        if best_score is None or math.isinf(best_score[0]):
            self.tier3_relaxations += 1
            best_score, best_elevator, best_queue, best_mapped = self._search_best_candidate(
                eligible_elevators=eligible_elevators,
                new_passenger=new_passenger,
                current_time=request.time_s,
                enforce_max_wait=False,
                enforce_direction=False,
            )

        # Physical capacity bounds remain strictly inviolable
        if (
            best_score is None
            or math.isinf(best_score[0])
            or best_elevator is None
            or best_queue is None
            or best_mapped is None
        ):
            raise RuntimeError(
                f"No physically feasible allocation for request {request.request_id} "
                f"({request.src} -> {request.dst}) under capacity constraints"
            )

        self.states[best_elevator.id].queue = best_queue
        for p, src_idx, dst_idx in best_mapped:
            p.src_stop_idx = src_idx
            p.dst_stop_idx = dst_idx
        self._passengers[best_elevator.id].append(new_passenger)

        response = Response(
            request_id=request.request_id,
            elevator_id=best_elevator.id,
        )
        self.validate_allocation(request, response)
        return response
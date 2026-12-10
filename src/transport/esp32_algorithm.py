import json
from typing import Any
from urllib import error, request as urllib_request
from algorithm.elevator_algorithm import ElevatorAlgorithm
from models.elevator_state import ElevatorState
from models.request import Request
from models.response import Response
from models.simulation_config import SimulationConfig


class RemoteEsp32Algorithm(ElevatorAlgorithm):
    """
    Hardware-in-the-loop Strategy adapter communicating over Wi-Fi (HTTP/JSON)
    with an ESP32-S3 microcontroller running the pure-C SmartDD allocator.
    """

    DEFAULT_PASSENGER_WEIGHT_KG = 75.0

    def __init__(
        self,
        config: SimulationConfig,
        base_url: str = "http://192.168.1.50",
        timeout_s: float = 3.0,
        alpha: float = 2.0,
        beta: float = 1.0,
        gamma: float = 1.0,
        max_wait_s: float = 120.0,
    ):
        super().__init__(config)
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self.tier2_relaxations: int = 0
        self.tier3_relaxations: int = 0
        self._initialize_controller(alpha, beta, gamma, max_wait_s)

    @property
    def name(self) -> str:
        return "ESP32-SmartDD"

    def _post_json(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{endpoint}"
        raw_bytes = json.dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            url=url,
            data=raw_bytes,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib_request.urlopen(req, timeout=self.timeout_s) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body) if body else {}
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"ESP32 HTTP {exc.code} on {endpoint}: {detail}") from exc
        except error.URLError as exc:
            raise ConnectionError(
                f"Failed to reach ESP32-S3 controller at {url}: {exc.reason}"
            ) from exc

    def _initialize_controller(
        self, alpha: float, beta: float, gamma: float, max_wait_s: float
    ) -> None:
        elevators_payload = [
            {
                "id": e.id,
                "floors": sorted(e.floors),
                "initial_floor": e.initial_floor,
                "max_weight_kg": e.max_weight_kg,
                "max_persons": e.max_persons,
                "door_open_s": e.door_open_s,
                "door_close_s": e.door_close_s,
                "max_speed_floors_per_s": e.max_speed_floors_per_s,
                "acceleration_floors_per_s2": e.acceleration_floors_per_s2,
                "mean_boarding_s": e.boarding_time_s.mean,
            }
            for e in self.config.building.elevators
        ]
        self._post_json(
            "/init",
            {
                "alpha": alpha,
                "beta": beta,
                "gamma": gamma,
                "max_wait_s": max_wait_s,
                "elevators": elevators_payload,
            },
        )

    def update_state(self, state: ElevatorState) -> None:
        super().update_state(state)
        payload: dict[str, Any] = {
            "elevator_id": state.elevator_id,
            "time_s": state.time_s,
            "floor": state.floor,
            "queue": list(state.queue),
            "persons": state.persons,
            "load_kg": state.load_kg,
        }
        if state.boarded_request_ids is not None:
            payload["boarded_request_ids"] = list(state.boarded_request_ids)

        self._post_json("/state", payload)

    def allocate(self, request: Request) -> Response:
        eligible = self.get_eligible_elevators(request)
        if not eligible:
            raise ValueError(
                f"No eligible elevator found for request {request.request_id} "
                f"({request.src} -> {request.dst})"
            )

        weight_kg = getattr(request, "weight_kg", None)
        if weight_kg is None:
            weight_kg = self.DEFAULT_PASSENGER_WEIGHT_KG

        data = self._post_json(
            "/allocate",
            {
                "request_id": request.request_id,
                "time_s": request.time_s,
                "src": request.src,
                "dst": request.dst,
                "weight_kg": float(weight_kg),
            },
        )

        elevator_id = str(data["elevator_id"])
        tier = int(data.get("tier", 1))
        if tier == 2:
            self.tier2_relaxations += 1
        elif tier == 3:
            self.tier3_relaxations += 1

        if "queue" in data and elevator_id in self.states:
            self.states[elevator_id].queue = [int(f) for f in data["queue"]]

        response = Response(request_id=request.request_id, elevator_id=elevator_id)
        self.validate_allocation(request, response)
        return response
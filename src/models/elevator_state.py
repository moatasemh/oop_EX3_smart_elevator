from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ElevatorState:
    """Real-time telemetry snapshot of a single elevator."""

    elevator_id: str
    time_s: float
    floor: int
    queue: list[int] = field(default_factory=list)
    persons: int = 0
    load_kg: float = 0.0
    boarded_request_ids: Optional[list[str]] = None
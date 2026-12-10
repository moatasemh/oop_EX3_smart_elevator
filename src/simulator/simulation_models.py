import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class PassengerMetrics:
    """Detailed lifecycle timestamps and service metrics for a single passenger request."""

    request_id: str
    elevator_id: str
    src: int
    dst: int
    request_time_s: float
    allocation_time_s: float
    pickup_time_s: Optional[float] = None
    dropoff_time_s: Optional[float] = None

    @property
    def wait_time_s(self) -> Optional[float]:
        if self.pickup_time_s is None:
            return None
        return max(0.0, self.pickup_time_s - self.request_time_s)

    @property
    def ride_time_s(self) -> Optional[float]:
        if self.pickup_time_s is None or self.dropoff_time_s is None:
            return None
        return max(0.0, self.dropoff_time_s - self.pickup_time_s)

    @property
    def total_time_s(self) -> Optional[float]:
        if self.dropoff_time_s is None:
            return None
        return max(0.0, self.dropoff_time_s - self.request_time_s)


@dataclass
class SimulationLogEntry:
    """
    Single chronological record matching Assignment Requirement #10:
    preserves request fields (time_s, src, dst) alongside allocation and stop events.
    """

    time_s: float
    event_type: str  # "ALLOCATION" or "STOP"
    request_id: str
    elevator_id: str
    floor: Optional[int]
    src: Optional[int]
    dst: Optional[int]
    persons_after: Optional[int] = None
    load_kg_after: Optional[float] = None


@dataclass
class SimulationMetrics:
    """Aggregated performance, fairness, and constraint-relaxation KPIs."""

    algorithm_name: str
    total_requests: int
    completed_requests: int
    avg_wait_time_s: float
    max_wait_time_s: float
    std_wait_time_s: float
    avg_ride_time_s: float
    avg_total_time_s: float
    std_total_time_s: float
    max_total_time_s: float
    total_stops: int
    total_floors_traveled: int
    simulation_duration_s: float
    tier2_relaxations: int = 0
    tier3_relaxations: int = 0


@dataclass
class SimulationResult:
    """Complete output package of a simulation run (metrics, logs, and per-passenger data)."""

    building_name: str
    algorithm_name: str
    metrics: SimulationMetrics
    passenger_metrics: list[PassengerMetrics] = field(default_factory=list)
    event_log: list[SimulationLogEntry] = field(default_factory=list)

    def to_csv(self, output_path: str | Path) -> Path:
        """Export the event log in the unified time-based allocation & stop CSV format."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = [
            "time_s",
            "event_type",
            "request_id",
            "elevator_id",
            "floor",
            "src",
            "dst",
            "persons_after",
            "load_kg_after",
        ]
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for entry in self.event_log:
                writer.writerow(
                    {
                        "time_s": f"{entry.time_s:.3f}",
                        "event_type": entry.event_type,
                        "request_id": entry.request_id,
                        "elevator_id": entry.elevator_id,
                        "floor": "" if entry.floor is None else entry.floor,
                        "src": "" if entry.src is None else entry.src,
                        "dst": "" if entry.dst is None else entry.dst,
                        "persons_after": "" if entry.persons_after is None else entry.persons_after,
                        "load_kg_after": "" if entry.load_kg_after is None else f"{entry.load_kg_after:.1f}",
                    }
                )
        return path
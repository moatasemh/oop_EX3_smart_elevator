"""Shared pytest fixtures for the Smart Elevator test suite."""
import copy
from pathlib import Path

import pytest

from models.building import Building
from models.request import Request
from models.simulation_config import SimulationConfig

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_CONFIG_PATH = PROJECT_ROOT / "configs" / "example.config.json"


@pytest.fixture
def example_config() -> SimulationConfig:
    """Real configuration from configs/example.config.json."""
    return SimulationConfig.from_json(str(EXAMPLE_CONFIG_PATH))


@pytest.fixture
def single_elevator_config(example_config: SimulationConfig) -> SimulationConfig:
    """Minimal building: 16 floors, 1 elevator, deterministic parameters."""
    template = example_config.building.elevators[0]
    e1 = copy.deepcopy(template)
    e1.id = "E1"
    e1.floors = set(range(0, 16))
    e1.initial_floor = 0
    e1.max_persons = 4
    e1.max_weight_kg = 320.0
    e1.max_speed_floors_per_s = 2.0
    e1.acceleration_floors_per_s2 = 1.0
    e1.door_open_s = 1.5
    e1.door_close_s = 1.5

    building = Building(
        name="SingleElevator",
        floors=set(range(0, 16)),
        elevators=[e1],
    )
    return SimulationConfig(building=building, seed=42)


@pytest.fixture
def two_elevator_config(example_config: SimulationConfig) -> SimulationConfig:
    """Two elevators with overlapping but not identical service ranges."""
    template = example_config.building.elevators[0]

    e1 = copy.deepcopy(template)
    e1.id = "E1"
    e1.floors = set(range(0, 16))
    e1.initial_floor = 0
    e1.max_persons = 4
    e1.max_weight_kg = 320.0
    e1.max_speed_floors_per_s = 2.0
    e1.acceleration_floors_per_s2 = 1.0
    e1.door_open_s = 1.5
    e1.door_close_s = 1.5

    e2 = copy.deepcopy(template)
    e2.id = "E2"
    e2.floors = {0, 10, 11, 12, 13, 14, 15}
    e2.initial_floor = 0
    e2.max_persons = 4
    e2.max_weight_kg = 320.0
    e2.max_speed_floors_per_s = 2.5
    e2.acceleration_floors_per_s2 = 1.2
    e2.door_open_s = 1.5
    e2.door_close_s = 1.5

    building = Building(
        name="TwoElevators",
        floors=set(range(0, 16)),
        elevators=[e1, e2],
    )
    return SimulationConfig(building=building, seed=42)


@pytest.fixture
def make_request():
    """Factory helper for creating Request instances concisely."""
    def _make(
        request_id: str = "R1",
        time_s: float = 0.0,
        src: int = 0,
        dst: int = 5,
    ) -> Request:
        return Request(request_id=request_id, time_s=time_s, src=src, dst=dst)
    return _make
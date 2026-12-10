"""Tests for SimulationConfig loading and validation."""
import json
from pathlib import Path

import pytest

from models.simulation_config import SimulationConfig


class TestFromDict:
    def test_rejects_non_integer_seed(self):
        with pytest.raises(ValueError, match="seed must be an integer"):
            SimulationConfig.from_dict({
                "seed": "forty-two",
                "building": {"name": "B", "floors": [0, 1], "elevators": []},
            })

    def test_rejects_bool_seed(self):
        # bool is int subclass - must be rejected
        with pytest.raises(ValueError, match="seed must be an integer"):
            SimulationConfig.from_dict({
                "seed": True,
                "building": {"name": "B", "floors": [0, 1], "elevators": []},
            })

    def test_rejects_building_with_no_valid_od_pairs(self):
        with pytest.raises(ValueError):
            SimulationConfig.from_dict({
                "seed": 42,
                "building": {
                    "name": "B", "floors": [0],
                    "elevators": [{
                        "id": "E1", "floors": [0], "initial_floor": 0,
                        "max_weight_kg": 500, "max_persons": 4,
                        "door_open_s": 1, "door_close_s": 1,
                        "max_speed_floors_per_s": 2, "acceleration_floors_per_s2": 1,
                        "boarding_time_s": {"mean": 1.5, "std": 0.3, "min": 0.5},
                    }],
                },
            })


class TestFromJson:
    def test_loads_example_config(self, example_config):
        assert example_config.seed > 0
        assert example_config.building.elevators

    def test_raises_on_missing_file(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            SimulationConfig.from_json(str(tmp_path / "missing.json"))
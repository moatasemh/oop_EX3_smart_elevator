import json
from models.building import Building
from models.validation import is_int, validate_keys


class SimulationConfig:
    ALLOWED_KEYS = {"seed", "building"}
    REQUIRED_KEYS = {"seed", "building"}

    def __init__(self, seed: int, building: Building):
        self.seed = seed
        self.building = building

    def validate(self) -> bool:
        """מוודא שיש בבניין לפחות מסלול נסיעה חוקי אחד."""
        if not self.building.get_valid_od_pairs():
            raise ValueError("Building has no valid (src, dst) floor pairs served by any elevator")
        return True

    @staticmethod
    def from_dict(data: dict) -> "SimulationConfig":
        validate_keys(data, SimulationConfig.ALLOWED_KEYS, SimulationConfig.REQUIRED_KEYS, "SimulationConfig")

        seed = data["seed"]
        if not is_int(seed):
            raise ValueError("SimulationConfig.seed must be an integer")

        building = Building.from_dict(data["building"])
        config = SimulationConfig(seed=seed, building=building)
        config.validate()
        return config

    @staticmethod
    def from_json(filepath: str) -> "SimulationConfig":
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return SimulationConfig.from_dict(data)
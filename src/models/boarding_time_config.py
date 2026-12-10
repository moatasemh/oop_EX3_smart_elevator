import random
from models.validation import is_number, validate_keys


class BoardingTimeConfig:
    ALLOWED_KEYS = {"mean", "std", "min"}
    REQUIRED_KEYS = {"mean", "std", "min"}

    def __init__(self, mean: float, std: float, min_time: float):
        self.mean = mean
        self.std = std
        self.min = min_time

    def sample(self, rng: random.Random) -> float:
        """מגריל זמן כניסה/יציאה מהתפלגות נורמלית חסומה מלמטה ב-min."""
        if self.std == 0:
            return float(self.mean)
        drawn = rng.gauss(self.mean, self.std)
        return max(float(self.min), drawn)

    @staticmethod
    def from_dict(data: dict) -> "BoardingTimeConfig":
        validate_keys(data, BoardingTimeConfig.ALLOWED_KEYS, BoardingTimeConfig.REQUIRED_KEYS, "boarding_time_s")

        mean = data["mean"]
        std = data["std"]
        min_val = data["min"]

        if not is_number(mean) or mean <= 0:
            raise ValueError("boarding_time_s.mean must be a number > 0")
        if not is_number(std) or std < 0:
            raise ValueError("boarding_time_s.std must be a number >= 0")
        if not is_number(min_val) or min_val < 0:
            raise ValueError("boarding_time_s.min must be a number >= 0")
        if min_val > mean:
            raise ValueError(f"boarding_time_s.min ({min_val}) must be <= mean ({mean})")

        return BoardingTimeConfig(float(mean), float(std), float(min_val))
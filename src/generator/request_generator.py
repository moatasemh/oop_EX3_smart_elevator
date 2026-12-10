import csv
import os
import random
from generator.request_provider import RequestProvider
from models.request import Request
from models.simulation_config import SimulationConfig


class RequestGenerator(RequestProvider):
    def __init__(
        self,
        config: SimulationConfig,
        num_requests: int = 25,
        duration_s: float = 120.0,
        pattern: str = "uniform",
    ):
        self.config = config
        self.num_requests = num_requests
        self.duration_s = duration_s
        self.pattern = pattern
        self.rng = random.Random(config.seed)
        self._valid_pairs = config.building.get_valid_od_pairs()

    def get_requests(self) -> list[Request]:
        return self.generate(self.num_requests, self.duration_s, self.pattern)

    def _pick_od_pair(self, pattern: str) -> tuple[int, int]:
        lobby = self.config.building.metadata.lobby_floor if self.config.building.metadata else None

        # אם נבחר תרחיש עומס ויש קומת לובי מוגדרת, 60% מהקריאות יתחילו או יסתיימו בלובי
        if pattern == "rush_hour" and lobby is not None and self.rng.random() < 0.6:
            lobby_pairs = [p for p in self._valid_pairs if p[0] == lobby or p[1] == lobby]
            if lobby_pairs:
                return self.rng.choice(lobby_pairs)

        return self.rng.choice(self._valid_pairs)

    def generate(self, num_requests: int, duration_s: float, pattern: str = "uniform") -> list[Request]:
        if num_requests < 0:
            raise ValueError("num_requests must be >= 0")
        if duration_s <= 0:
            raise ValueError("duration_s must be > 0")

        # מגרילים זמנים וממיינים מראש כדי שמזהי הבקשות R1, R2... יהיו עקביים כרונולוגית
        raw_times = sorted(round(self.rng.uniform(0.0, duration_s), 2) for _ in range(num_requests))

        requests: list[Request] = []
        for idx, time_s in enumerate(raw_times, start=1):
            src, dst = self._pick_od_pair(pattern)
            requests.append(Request(request_id=f"R{idx}", time_s=time_s, src=src, dst=dst))

        # מיון לפי החוזה (סעיף 11): קודם לפי time_s עולה, ובזמן זהה לפי request_id
        requests.sort(key=lambda r: (r.time_s, r.request_id))
        return requests

    @staticmethod
    def save_to_csv(requests: list[Request], filepath: str) -> None:
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["request_id", "time_s", "src", "dst"])
            for req in requests:
                writer.writerow(req.to_csv_row())
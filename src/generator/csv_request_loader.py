import csv
from generator.request_provider import RequestProvider
from models.request import Request
from models.simulation_config import SimulationConfig


class CsvRequestLoader(RequestProvider):
    def __init__(self, config: SimulationConfig, filepath: str):
        self.config = config
        self.filepath = filepath

    def get_requests(self) -> list[Request]:
        requests: list[Request] = []
        with open(self.filepath, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                req = Request.from_dict({
                    "request_id": row["request_id"],
                    "time_s": float(row["time_s"]),
                    "src": int(row["src"]),
                    "dst": int(row["dst"]),
                })
                if not self.config.building.has_valid_elevator(req.src, req.dst):
                    raise ValueError(
                        f"CSV request {req.request_id} ({req.src}->{req.dst}) has no valid elevator in building"
                    )
                requests.append(req)

        requests.sort(key=lambda r: (r.time_s, r.request_id))
        return requests
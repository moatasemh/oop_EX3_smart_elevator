from models.validation import is_int, is_number, validate_keys


class Request:
    ALLOWED_KEYS = {"request_id", "time_s", "src", "dst"}
    REQUIRED_KEYS = ALLOWED_KEYS

    def __init__(self, request_id: str, time_s: float, src: int, dst: int):
        self.request_id = request_id
        self.time_s = time_s
        self.src = src
        self.dst = dst

    def to_csv_row(self) -> list[str]:
        return [self.request_id, f"{self.time_s:.2f}", str(self.src), str(self.dst)]

    @staticmethod
    def from_dict(data: dict) -> "Request":
        validate_keys(data, Request.ALLOWED_KEYS, Request.REQUIRED_KEYS, "Request")
        if not isinstance(data["request_id"], str) or len(data["request_id"]) < 1:
            raise ValueError("Request.request_id must be a non-empty string")
        if not is_number(data["time_s"]) or data["time_s"] < 0:
            raise ValueError("Request.time_s must be a number >= 0")
        if not is_int(data["src"]) or not is_int(data["dst"]):
            raise ValueError("Request.src and dst must be integers")
        if data["src"] == data["dst"]:
            raise ValueError("Request.src and dst must be different")
        return Request(data["request_id"], float(data["time_s"]), data["src"], data["dst"])
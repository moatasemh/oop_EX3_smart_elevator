from models.validation import validate_keys


class Response:
    """Allocation decision returned by an algorithm for a specific passenger request."""

    ALLOWED_KEYS = {"request_id", "elevator_id"}
    REQUIRED_KEYS = ALLOWED_KEYS

    def __init__(self, request_id: str, elevator_id: str):
        if not isinstance(request_id, str) or len(request_id) < 1:
            raise ValueError("Response.request_id must be a non-empty string")
        if not isinstance(elevator_id, str) or len(elevator_id) < 1:
            raise ValueError("Response.elevator_id must be a non-empty string")

        self.request_id = request_id
        self.elevator_id = elevator_id

    def to_dict(self) -> dict:
        """Serialize allocation response into a JSON-compatible dictionary."""
        return {
            "request_id": self.request_id,
            "elevator_id": self.elevator_id,
        }

    @staticmethod
    def from_dict(data: dict) -> "Response":
        """Deserialize and validate an incoming JSON response dictionary."""
        validate_keys(data, Response.ALLOWED_KEYS, Response.REQUIRED_KEYS, "Response")
        return Response(
            request_id=data["request_id"],
            elevator_id=data["elevator_id"],
        )
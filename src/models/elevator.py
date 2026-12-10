from models.boarding_time_config import BoardingTimeConfig
from models.validation import is_int, is_number, parse_floors, validate_keys


class Elevator:
    ALLOWED_KEYS = {
        "id",
        "floors",
        "initial_floor",
        "max_weight_kg",
        "max_persons",
        "door_open_s",
        "door_close_s",
        "max_speed_floors_per_s",
        "acceleration_floors_per_s2",
        "boarding_time_s",
    }
    REQUIRED_KEYS = ALLOWED_KEYS

    def __init__(
        self,
        elevator_id: str,
        floors: set[int],
        initial_floor: int,
        max_weight_kg: float,
        max_persons: int,
        door_open_s: float,
        door_close_s: float,
        max_speed_floors_per_s: float,
        acceleration_floors_per_s2: float,
        boarding_time_s: BoardingTimeConfig,
    ):
        self.id = elevator_id
        self.floors = floors
        self.initial_floor = initial_floor
        self.max_weight_kg = max_weight_kg
        self.max_persons = max_persons
        self.door_open_s = door_open_s
        self.door_close_s = door_close_s
        self.max_speed_floors_per_s = max_speed_floors_per_s
        self.acceleration_floors_per_s2 = acceleration_floors_per_s2
        self.boarding_time_s = boarding_time_s

    def check_floor(self, src: int, dst: int) -> bool:
        """מחזיר True אם המעלית משרתת גם את קומת המקור וגם את קומת היעד."""
        return src in self.floors and dst in self.floors

    @staticmethod
    def from_dict(data: dict) -> "Elevator":
        validate_keys(data, Elevator.ALLOWED_KEYS, Elevator.REQUIRED_KEYS, "Elevator")

        elevator_id = data["id"]
        if not isinstance(elevator_id, str) or len(elevator_id) < 1:
            raise ValueError("Elevator.id must be a non-empty string")

        floors = parse_floors(data["floors"], f"Elevator[{elevator_id}]")

        initial_floor = data["initial_floor"]
        if not is_int(initial_floor):
            raise ValueError(f"Elevator[{elevator_id}].initial_floor must be an integer")
        if initial_floor not in floors:
            raise ValueError(f"Elevator[{elevator_id}].initial_floor ({initial_floor}) is not in its served floors")

        for field in ("max_weight_kg", "max_speed_floors_per_s", "acceleration_floors_per_s2"):
            if not is_number(data[field]) or data[field] <= 0:
                raise ValueError(f"Elevator[{elevator_id}].{field} must be a number > 0")

        for field in ("door_open_s", "door_close_s"):
            if not is_number(data[field]) or data[field] < 0:
                raise ValueError(f"Elevator[{elevator_id}].{field} must be a number >= 0")

        if not is_int(data["max_persons"]) or data["max_persons"] < 1:
            raise ValueError(f"Elevator[{elevator_id}].max_persons must be an integer >= 1")

        boarding_cfg = BoardingTimeConfig.from_dict(data["boarding_time_s"])

        return Elevator(
            elevator_id=elevator_id,
            floors=floors,
            initial_floor=initial_floor,
            max_weight_kg=float(data["max_weight_kg"]),
            max_persons=data["max_persons"],
            door_open_s=float(data["door_open_s"]),
            door_close_s=float(data["door_close_s"]),
            max_speed_floors_per_s=float(data["max_speed_floors_per_s"]),
            acceleration_floors_per_s2=float(data["acceleration_floors_per_s2"]),
            boarding_time_s=boarding_cfg,
        )
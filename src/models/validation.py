from typing import Any


def is_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def validate_keys(data: dict, allowed_keys: set[str], required_keys: set[str], context: str) -> None:
    if not isinstance(data, dict):
        raise ValueError(f"{context} must be a JSON object (dict)")

    actual_keys = set(data.keys())
    unknown_keys = actual_keys - allowed_keys
    if unknown_keys:
        raise ValueError(f"Unknown keys in {context}: {unknown_keys}")

    missing_keys = required_keys - actual_keys
    if missing_keys:
        raise ValueError(f"Missing required keys in {context}: {missing_keys}")


def parse_floors(raw_floors: Any, context: str) -> set[int]:
    """ממיר טווח {min, max} או רשימת קומות לקבוצת שלמים מאומתת לפי סעיף 3 בחוזה."""
    if isinstance(raw_floors, dict):
        validate_keys(raw_floors, {"min", "max"}, {"min", "max"}, f"{context}.floors")
        min_f = raw_floors["min"]
        max_f = raw_floors["max"]
        if not is_int(min_f) or not is_int(max_f):
            raise ValueError(f"{context}.floors 'min' and 'max' must be integers")
        if max_f < min_f:
            raise ValueError(f"{context}.floors 'max' ({max_f}) must be >= 'min' ({min_f})")
        return set(range(min_f, max_f + 1))

    if isinstance(raw_floors, list):
        if len(raw_floors) < 1:
            raise ValueError(f"{context}.floors array must contain at least 1 floor")
        if not all(is_int(f) for f in raw_floors):
            raise ValueError(f"{context}.floors array must contain only integers")
        floors_set = set(raw_floors)
        if len(floors_set) != len(raw_floors):
            raise ValueError(f"{context}.floors array must not contain duplicate floors")
        return floors_set

    raise ValueError(f"{context}.floors must be either a {{min, max}} object or a list of integers")
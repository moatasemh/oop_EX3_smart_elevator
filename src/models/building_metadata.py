from typing import Optional
from models.validation import is_int, validate_keys


class BuildingMetadata:
    ALLOWED_KEYS = {"building_type", "lobby_floor", "occupants", "timezone", "notes"}
    REQUIRED_KEYS: set[str] = set()
    VALID_BUILDING_TYPES = {"office", "residential", "hotel", "hospital", "mixed"}

    def __init__(
        self,
        building_type: Optional[str] = None,
        lobby_floor: Optional[int] = None,
        occupants: Optional[int] = None,
        timezone: Optional[str] = None,
        notes: Optional[str] = None,
    ):
        self.building_type = building_type
        self.lobby_floor = lobby_floor
        self.occupants = occupants
        self.timezone = timezone
        self.notes = notes

    @staticmethod
    def from_dict(data: dict) -> "BuildingMetadata":
        validate_keys(data, BuildingMetadata.ALLOWED_KEYS, BuildingMetadata.REQUIRED_KEYS, "BuildingMetadata")

        building_type = data.get("building_type")
        if building_type is not None and building_type not in BuildingMetadata.VALID_BUILDING_TYPES:
            raise ValueError(f"Invalid building_type: {building_type}")

        lobby_floor = data.get("lobby_floor")
        if lobby_floor is not None and not is_int(lobby_floor):
            raise ValueError("BuildingMetadata.lobby_floor must be an integer")

        occupants = data.get("occupants")
        if occupants is not None and (not is_int(occupants) or occupants < 0):
            raise ValueError("BuildingMetadata.occupants must be an integer >= 0")

        timezone = data.get("timezone")
        if timezone is not None and not isinstance(timezone, str):
            raise ValueError("BuildingMetadata.timezone must be a string")

        notes = data.get("notes")
        if notes is not None and not isinstance(notes, str):
            raise ValueError("BuildingMetadata.notes must be a string")

        return BuildingMetadata(
            building_type=building_type,
            lobby_floor=lobby_floor,
            occupants=occupants,
            timezone=timezone,
            notes=notes,
        )
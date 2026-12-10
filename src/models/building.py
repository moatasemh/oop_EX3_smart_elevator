from typing import Optional
from models.building_metadata import BuildingMetadata
from models.elevator import Elevator
from models.validation import parse_floors, validate_keys


class Building:
    ALLOWED_KEYS = {"name", "address", "floors", "metadata", "elevators"}
    REQUIRED_KEYS = {"name", "floors", "elevators"}

    def __init__(
        self,
        name: str,
        floors: set[int],
        elevators: list[Elevator],
        address: Optional[str] = None,
        metadata: Optional[BuildingMetadata] = None,
    ):
        self.name = name
        self.address = address
        self.floors = floors
        self.elevators = elevators
        self.metadata = metadata

    def get_eligible_elevators(self, src: int, dst: int) -> list[Elevator]:
        """Return all elevators in the building that serve both src and dst."""
        return [e for e in self.elevators if e.check_floor(src, dst)]

    def has_valid_elevator(self, src: int, dst: int) -> bool:
        """Check whether at least one elevator can serve the given route."""
        return len(self.get_eligible_elevators(src, dst)) > 0

    def get_valid_od_pairs(self) -> list[tuple[int, int]]:
        """Return all valid (src, dst) floor pairs in the building where src != dst."""
        sorted_floors = sorted(self.floors)
        valid_pairs = []
        for src in sorted_floors:
            for dst in sorted_floors:
                if src != dst and self.has_valid_elevator(src, dst):
                    valid_pairs.append((src, dst))
        return valid_pairs

    @staticmethod
    def from_dict(data: dict) -> "Building":
        validate_keys(data, Building.ALLOWED_KEYS, Building.REQUIRED_KEYS, "Building")

        name = data["name"]
        if not isinstance(name, str) or len(name) < 1:
            raise ValueError("Building.name must be a non-empty string")

        address = data.get("address")
        if address is not None and not isinstance(address, str):
            raise ValueError("Building.address must be a string")

        floors = parse_floors(data["floors"], "Building")

        metadata = None
        if "metadata" in data:
            metadata = BuildingMetadata.from_dict(data["metadata"])
            if metadata.lobby_floor is not None and metadata.lobby_floor not in floors:
                raise ValueError(f"BuildingMetadata.lobby_floor ({metadata.lobby_floor}) is not in building floors")

        raw_elevators = data["elevators"]
        if not isinstance(raw_elevators, list) or len(raw_elevators) < 1:
            raise ValueError("Building.elevators must be a non-empty list")

        elevators: list[Elevator] = []
        seen_ids: set[str] = set()
        for raw_elev in raw_elevators:
            elev = Elevator.from_dict(raw_elev)
            if elev.id in seen_ids:
                raise ValueError(f"Duplicate elevator id found: '{elev.id}'")
            if not elev.floors.issubset(floors):
                raise ValueError(f"Elevator '{elev.id}' serves floors outside building floors")
            seen_ids.add(elev.id)
            elevators.append(elev)

        return Building(
            name=name,
            floors=floors,
            elevators=elevators,
            address=address,
            metadata=metadata,
        )
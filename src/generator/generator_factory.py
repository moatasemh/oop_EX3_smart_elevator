from generator.csv_request_loader import CsvRequestLoader
from generator.request_generator import RequestGenerator
from generator.request_provider import RequestProvider
from models.simulation_config import SimulationConfig


class GeneratorFactory:
    @staticmethod
    def create(
        source_type: str,
        config: SimulationConfig,
        num_requests: int = 25,
        duration_s: float = 120.0,
        csv_filepath: str = "data/requests.csv",
    ) -> RequestProvider:
        normalized = source_type.strip().lower()

        if normalized in {"uniform", "rush_hour"}:
            return RequestGenerator(
                config=config,
                num_requests=num_requests,
                duration_s=duration_s,
                pattern=normalized,
            )

        if normalized == "csv":
            return CsvRequestLoader(config=config, filepath=csv_filepath)

        raise ValueError(f"Unknown request source type: '{source_type}'")
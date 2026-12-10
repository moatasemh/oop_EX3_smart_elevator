from typing import Any
from algorithm.elevator_algorithm import ElevatorAlgorithm
from algorithm.fcfs_algorithm import FCFSAlgorithm
from algorithm.smart_dd_algorithm import SmartDDAlgorithm
from models.simulation_config import SimulationConfig
from transport.esp32_algorithm import RemoteEsp32Algorithm


class AlgorithmFactory:
    """Factory responsible for instantiating concrete ElevatorAlgorithm strategies."""

    @staticmethod
    def create(
        algorithm_name: str, config: SimulationConfig, **kwargs: Any
    ) -> ElevatorAlgorithm:
        normalized = algorithm_name.strip().lower()

        if normalized == "fcfs":
            if kwargs:
                raise TypeError(f"FCFSAlgorithm does not accept extra arguments: {list(kwargs)}")
            return FCFSAlgorithm(config)

        if normalized == "smart_dd":
            if kwargs:
                raise TypeError(f"SmartDDAlgorithm does not accept extra arguments: {list(kwargs)}")
            return SmartDDAlgorithm(config)

        if normalized == "esp32":
            return RemoteEsp32Algorithm(config, **kwargs)

        raise ValueError(f"Unknown algorithm: '{algorithm_name}'")
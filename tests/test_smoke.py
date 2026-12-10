"""Smoke test: verifies imports and fixtures work before real tests run."""


def test_imports_work():
    from algorithm.algorithm_factory import AlgorithmFactory
    from models.request import Request
    from simulator.elevator_simulator import ElevatorSimulator
    from simulator.simulation_facade import SimulationFacade
    assert AlgorithmFactory is not None
    assert Request is not None
    assert ElevatorSimulator is not None
    assert SimulationFacade is not None


def test_conftest_fixtures(example_config, single_elevator_config):
    assert example_config.building is not None
    assert single_elevator_config.building.elevators[0].id == "E1"


def test_fcfs_simple(single_elevator_config):
    from algorithm.fcfs_algorithm import FCFSAlgorithm
    from models.request import Request

    alg = FCFSAlgorithm(single_elevator_config)
    response = alg.allocate(Request("R1", 0.0, 0, 5))
    assert response.elevator_id == "E1"
    assert alg.states["E1"].queue == [0, 5]


def test_smart_dd_simple(single_elevator_config):
    from algorithm.smart_dd_algorithm import SmartDDAlgorithm
    from models.request import Request

    alg = SmartDDAlgorithm(single_elevator_config)
    response = alg.allocate(Request("R1", 0.0, 2, 8))
    assert response.elevator_id == "E1"
    assert alg.states["E1"].queue == [2, 8]
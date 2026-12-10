"""Tests for AlgorithmFactory."""
import pytest

from algorithm.algorithm_factory import AlgorithmFactory
from algorithm.fcfs_algorithm import FCFSAlgorithm
from algorithm.smart_dd_algorithm import SmartDDAlgorithm


class TestFactory:
    def test_fcfs(self, example_config):
        assert isinstance(AlgorithmFactory.create("fcfs", example_config), FCFSAlgorithm)

    def test_smart_dd(self, example_config):
        assert isinstance(AlgorithmFactory.create("smart_dd", example_config), SmartDDAlgorithm)

    def test_case_insensitive(self, example_config):
        assert isinstance(AlgorithmFactory.create("FCFS", example_config), FCFSAlgorithm)
        assert isinstance(AlgorithmFactory.create("SMART_DD", example_config), SmartDDAlgorithm)

    def test_strips_whitespace(self, example_config):
        assert isinstance(AlgorithmFactory.create("  smart_dd  ", example_config), SmartDDAlgorithm)

    def test_unknown_raises(self, example_config):
        with pytest.raises(ValueError, match="Unknown algorithm"):
            AlgorithmFactory.create("greedy", example_config)
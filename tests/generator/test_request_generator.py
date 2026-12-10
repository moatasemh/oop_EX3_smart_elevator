"""Tests for generator/request_generator.py."""
import pytest

from generator.request_generator import RequestGenerator


class TestDeterminism:
    def test_same_seed_produces_identical_requests(self, example_config):
        gen1 = RequestGenerator(example_config, num_requests=20, duration_s=60.0)
        gen2 = RequestGenerator(example_config, num_requests=20, duration_s=60.0)
        assert [r.to_csv_row() for r in gen1.get_requests()] == \
               [r.to_csv_row() for r in gen2.get_requests()]


class TestOutputShape:
    def test_exactly_n_requests(self, example_config):
        gen = RequestGenerator(example_config, num_requests=25, duration_s=60.0)
        assert len(gen.get_requests()) == 25

    def test_zero_requests(self, example_config):
        gen = RequestGenerator(example_config, num_requests=0, duration_s=60.0)
        assert gen.get_requests() == []

    def test_requests_sorted_by_time_then_id(self, example_config):
        gen = RequestGenerator(example_config, num_requests=30, duration_s=60.0)
        reqs = gen.get_requests()
        assert reqs == sorted(reqs, key=lambda r: (r.time_s, r.request_id))

    def test_times_within_duration(self, example_config):
        gen = RequestGenerator(example_config, num_requests=50, duration_s=120.0)
        assert all(0 <= r.time_s <= 120.0 for r in gen.get_requests())


class TestODPairs:
    def test_all_pairs_are_valid_in_building(self, example_config):
        gen = RequestGenerator(example_config, num_requests=50, duration_s=60.0)
        building = example_config.building
        for r in gen.get_requests():
            assert building.has_valid_elevator(r.src, r.dst)

    def test_src_differs_from_dst(self, example_config):
        gen = RequestGenerator(example_config, num_requests=50, duration_s=60.0)
        for r in gen.get_requests():
            assert r.src != r.dst


class TestPatterns:
    def test_rush_hour_biases_toward_lobby(self, example_config):
        """With rush_hour, ~60% of pairs touch lobby_floor. With uniform, fewer."""
        lobby = example_config.building.metadata.lobby_floor

        rush = RequestGenerator(example_config, num_requests=200,
                                duration_s=120.0, pattern="rush_hour")
        rush_touching = sum(
            1 for r in rush.get_requests() if lobby in (r.src, r.dst)
        )

        uniform = RequestGenerator(example_config, num_requests=200,
                                   duration_s=120.0, pattern="uniform")
        uniform_touching = sum(
            1 for r in uniform.get_requests() if lobby in (r.src, r.dst)
        )

        # statistically rush_hour should strictly favor lobby
        assert rush_touching > uniform_touching


class TestValidation:
    def test_rejects_negative_num_requests(self, example_config):
        with pytest.raises(ValueError, match="num_requests"):
            RequestGenerator(example_config, num_requests=-1, duration_s=10.0).generate(-1, 10.0)

    def test_rejects_non_positive_duration(self, example_config):
        with pytest.raises(ValueError, match="duration_s"):
            RequestGenerator(example_config, num_requests=5, duration_s=0.0).generate(5, 0.0)


class TestSaveToCsv:
    def test_round_trip(self, example_config, tmp_path):
        gen = RequestGenerator(example_config, num_requests=10, duration_s=30.0)
        reqs = gen.get_requests()
        path = tmp_path / "out.csv"
        RequestGenerator.save_to_csv(reqs, str(path))
        assert path.exists()
        lines = path.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 11  # header + 10 rows
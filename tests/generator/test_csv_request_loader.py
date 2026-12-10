"""Tests for generator/csv_request_loader.py."""
from pathlib import Path

import pytest

from generator.csv_request_loader import CsvRequestLoader


def _write_csv(path: Path, rows: list[str]) -> None:
    content = "request_id,time_s,src,dst\n" + "\n".join(rows)
    path.write_text(content, encoding="utf-8")


class TestCsvLoader:
    def test_loads_valid_file_sorted(self, example_config, tmp_path):
        path = tmp_path / "req.csv"
        _write_csv(path, ["R2,5.0,0,3", "R1,1.0,0,2", "R3,5.0,0,4"])
        loader = CsvRequestLoader(example_config, str(path))
        reqs = loader.get_requests()
        assert [r.request_id for r in reqs] == ["R1", "R2", "R3"]

    def test_rejects_invalid_route(self, example_config, tmp_path):
        path = tmp_path / "req.csv"
        _write_csv(path, ["R1,1.0,0,999"])
        with pytest.raises(ValueError, match="no valid elevator"):
            CsvRequestLoader(example_config, str(path)).get_requests()

    def test_empty_file_returns_empty_list(self, example_config, tmp_path):
        path = tmp_path / "req.csv"
        path.write_text("request_id,time_s,src,dst\n", encoding="utf-8")
        assert CsvRequestLoader(example_config, str(path)).get_requests() == []
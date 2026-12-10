"""Tests for the Request value object."""
import pytest

from models.request import Request


class TestRequestConstruction:
    def test_valid_request(self):
        r = Request("R1", 3.5, 0, 5)
        assert (r.request_id, r.time_s, r.src, r.dst) == ("R1", 3.5, 0, 5)

    def test_to_csv_row_has_4_columns(self):
        assert len(Request("R1", 1.234, 0, 5).to_csv_row()) == 4

    def test_to_csv_row_formats_time_to_2_decimals(self):
        assert Request("R1", 1.2345, 0, 5).to_csv_row()[1] == "1.23"


class TestRequestFromDict:
    def test_valid(self):
        r = Request.from_dict({"request_id": "R1", "time_s": 1.0, "src": 0, "dst": 5})
        assert r.request_id == "R1"

    def test_rejects_same_src_and_dst(self):
        with pytest.raises(ValueError, match="must be different"):
            Request.from_dict({"request_id": "R1", "time_s": 1.0, "src": 5, "dst": 5})

    def test_rejects_negative_time(self):
        with pytest.raises(ValueError, match=">= 0"):
            Request.from_dict({"request_id": "R1", "time_s": -1.0, "src": 0, "dst": 5})

    def test_rejects_non_integer_src(self):
        with pytest.raises(ValueError, match="integers"):
            Request.from_dict({"request_id": "R1", "time_s": 1.0, "src": 1.5, "dst": 5})

    def test_rejects_empty_request_id(self):
        with pytest.raises(ValueError, match="non-empty string"):
            Request.from_dict({"request_id": "", "time_s": 1.0, "src": 0, "dst": 5})
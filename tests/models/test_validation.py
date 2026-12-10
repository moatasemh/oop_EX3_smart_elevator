"""Tests for models/validation.py primitive validators."""
import pytest

from models.validation import is_int, is_number, parse_floors, validate_keys


class TestIsInt:
    def test_accepts_plain_int(self):
        assert is_int(0) and is_int(-5) and is_int(42)

    def test_rejects_bool(self):
        # bool is a subclass of int - must be excluded explicitly
        assert not is_int(True) and not is_int(False)

    def test_rejects_float_str_none(self):
        assert not is_int(1.0) and not is_int("1") and not is_int(None)


class TestIsNumber:
    def test_accepts_int_and_float(self):
        assert is_number(0) and is_number(3.14) and is_number(-2.5)

    def test_rejects_bool(self):
        assert not is_number(True) and not is_number(False)

    def test_rejects_str_none_list(self):
        assert not is_number("3.14") and not is_number(None) and not is_number([])


class TestValidateKeys:
    def test_passes_when_keys_match(self):
        validate_keys({"a": 1, "b": 2}, {"a", "b"}, {"a"}, "Test")

    def test_raises_on_unknown_key(self):
        with pytest.raises(ValueError, match="Unknown keys"):
            validate_keys({"a": 1, "z": 2}, {"a", "b"}, {"a"}, "Test")

    def test_raises_on_missing_key(self):
        with pytest.raises(ValueError, match="Missing required keys"):
            validate_keys({"a": 1}, {"a", "b"}, {"a", "b"}, "Test")

    def test_raises_on_non_dict(self):
        with pytest.raises(ValueError, match="must be a JSON object"):
            validate_keys([], {"a"}, set(), "Test")


class TestParseFloors:
    def test_dict_range(self):
        assert parse_floors({"min": 0, "max": 5}, "Test") == set(range(0, 6))

    def test_dict_range_single_floor(self):
        assert parse_floors({"min": 3, "max": 3}, "Test") == {3}

    def test_list(self):
        assert parse_floors([1, 3, 5], "Test") == {1, 3, 5}

    def test_rejects_empty_list(self):
        with pytest.raises(ValueError, match="at least 1 floor"):
            parse_floors([], "Test")

    def test_rejects_duplicate_floors_in_list(self):
        with pytest.raises(ValueError, match="duplicate"):
            parse_floors([1, 2, 1], "Test")

    def test_rejects_float_floors(self):
        with pytest.raises(ValueError, match="only integers"):
            parse_floors([1.5, 2], "Test")

    def test_rejects_inverted_range(self):
        with pytest.raises(ValueError, match="must be >= 'min'"):
            parse_floors({"min": 5, "max": 1}, "Test")

    def test_rejects_invalid_type(self):
        with pytest.raises(ValueError, match="must be either"):
            parse_floors("0-5", "Test")
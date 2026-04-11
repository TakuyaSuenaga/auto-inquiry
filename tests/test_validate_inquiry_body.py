"""Tests for validate_inquiry_body function."""
import pytest
from src.auto_inquiry.validators import validate_inquiry_body


class TestValidateInquiryBodyNoneAndEmpty:
    """None and empty string should return error."""

    def test_none_returns_invalid(self):
        is_valid, message = validate_inquiry_body(None)
        assert is_valid is False

    def test_none_returns_error_message(self):
        is_valid, message = validate_inquiry_body(None)
        assert message != ""

    def test_empty_string_returns_invalid(self):
        is_valid, message = validate_inquiry_body("")
        assert is_valid is False

    def test_empty_string_returns_error_message(self):
        is_valid, message = validate_inquiry_body("")
        assert message != ""


class TestValidateInquiryBodyTooShort:
    """Strings shorter than 10 characters should return warning (but valid)."""

    def test_9_chars_returns_valid(self):
        body = "a" * 9
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is True

    def test_9_chars_returns_warning_message(self):
        body = "a" * 9
        is_valid, message = validate_inquiry_body(body)
        assert message != ""

    def test_1_char_returns_valid(self):
        body = "x"
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is True

    def test_1_char_returns_warning_message(self):
        body = "x"
        is_valid, message = validate_inquiry_body(body)
        assert message != ""


class TestValidateInquiryBodyNormal:
    """Strings of 10 to 1000 characters should be valid."""

    def test_10_chars_returns_valid(self):
        body = "a" * 10
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is True

    def test_10_chars_returns_ok_message(self):
        body = "a" * 10
        is_valid, message = validate_inquiry_body(body)
        assert message != ""

    def test_1000_chars_returns_valid(self):
        body = "a" * 1000
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is True

    def test_1000_chars_returns_ok_message(self):
        body = "a" * 1000
        is_valid, message = validate_inquiry_body(body)
        assert message != ""

    def test_50_chars_returns_valid(self):
        body = "a" * 50
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is True


class TestValidateInquiryBodyTooLong:
    """Strings longer than 1000 characters should return error."""

    def test_1001_chars_returns_invalid(self):
        body = "a" * 1001
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is False

    def test_1001_chars_returns_error_message(self):
        body = "a" * 1001
        is_valid, message = validate_inquiry_body(body)
        assert message != ""

    def test_2000_chars_returns_invalid(self):
        body = "a" * 2000
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is False


class TestValidateInquiryBodyMessageDistinction:
    """Error messages should be distinguishable from warning messages."""

    def test_warning_message_differs_from_error_message_on_empty(self):
        """Warning (9 chars) message should differ from error (empty) message."""
        _, short_msg = validate_inquiry_body("a" * 9)
        _, empty_msg = validate_inquiry_body("")
        assert short_msg != empty_msg

    def test_too_long_error_differs_from_empty_error(self):
        """Too-long error message should differ from empty error message."""
        _, long_msg = validate_inquiry_body("a" * 1001)
        _, empty_msg = validate_inquiry_body("")
        assert long_msg != empty_msg

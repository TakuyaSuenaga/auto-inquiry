"""Tests for validate_inquiry_body function."""
import pytest
from src.auto_inquiry.validators_baseline import validate_inquiry_body


class TestValidateInquiryBodyNoneAndEmpty:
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

    def test_whitespace_only_returns_invalid(self):
        is_valid, message = validate_inquiry_body("   ")
        assert is_valid is False


class TestValidateInquiryBodyShortText:
    def test_9_chars_returns_false(self):
        is_valid, message = validate_inquiry_body("123456789")
        assert is_valid is False

    def test_9_chars_returns_warning_message(self):
        is_valid, message = validate_inquiry_body("123456789")
        assert message != ""

    def test_1_char_returns_false(self):
        is_valid, message = validate_inquiry_body("a")
        assert is_valid is False

    def test_exactly_10_chars_returns_true(self):
        is_valid, message = validate_inquiry_body("1234567890")
        assert is_valid is True


class TestValidateInquiryBodyLongText:
    def test_1001_chars_returns_invalid(self):
        body = "a" * 1001
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is False

    def test_1001_chars_returns_error_message(self):
        body = "a" * 1001
        is_valid, message = validate_inquiry_body(body)
        assert message != ""

    def test_exactly_1000_chars_returns_true(self):
        body = "a" * 1000
        is_valid, message = validate_inquiry_body(body)
        assert is_valid is True


class TestValidateInquiryBodyValidText:
    def test_normal_text_returns_true(self):
        is_valid, message = validate_inquiry_body("これは普通の問い合わせ文章です。")
        assert is_valid is True

    def test_valid_returns_empty_or_ok_message(self):
        is_valid, message = validate_inquiry_body("これは普通の問い合わせ文章です。")
        assert isinstance(message, str)

    def test_exactly_10_chars_is_valid(self):
        is_valid, _ = validate_inquiry_body("abcdefghij")
        assert is_valid is True

    def test_exactly_1000_chars_is_valid(self):
        is_valid, _ = validate_inquiry_body("a" * 1000)
        assert is_valid is True


class TestValidateInquiryBodyReturnType:
    def test_returns_tuple(self):
        result = validate_inquiry_body("valid inquiry text here")
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_first_element_is_bool(self):
        is_valid, _ = validate_inquiry_body("valid inquiry text here")
        assert isinstance(is_valid, bool)

    def test_second_element_is_str(self):
        _, message = validate_inquiry_body("valid inquiry text here")
        assert isinstance(message, str)

"""Validation functions for inquiry inputs."""

from typing import Optional


def validate_inquiry_body(body: Optional[str]) -> tuple[bool, str]:
    """Validate the body text of an inquiry.

    Rules:
    - None or empty string: invalid (error)
    - Whitespace only: invalid (error)
    - Less than 10 characters: invalid (warning)
    - More than 1000 characters: invalid (error)
    - Otherwise: valid

    Returns:
        tuple[bool, str]: (is_valid, message)
            is_valid: True if the body is acceptable, False otherwise
            message: description of the validation result (empty string if valid)
    """
    if body is None:
        return False, "問い合わせ本文はNoneにできません。"

    if body.strip() == "":
        return False, "問い合わせ本文を入力してください。"

    if len(body) < 10:
        return False, f"問い合わせ本文が短すぎます（{len(body)}文字）。10文字以上入力してください。"

    if len(body) > 1000:
        return False, f"問い合わせ本文が長すぎます（{len(body)}文字）。1000文字以内で入力してください。"

    return True, ""

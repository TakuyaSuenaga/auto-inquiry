"""Validators for inquiry data."""

_MIN_BODY_LENGTH = 10
_MAX_BODY_LENGTH = 1000


def validate_inquiry_body(body: str) -> tuple[bool, str]:
    """Validate the body of an inquiry.

    Args:
        body: The inquiry body text to validate.

    Returns:
        tuple[bool, str]: (is_valid, message)
            - None or empty string: (False, error message)
            - Less than 10 characters: (True, warning message)
            - More than 1000 characters: (False, error message)
            - 10 to 1000 characters: (True, ok message)
    """
    if not body:
        return (False, "問い合わせ本文を入力してください。")

    if len(body) > _MAX_BODY_LENGTH:
        return (False, f"問い合わせ本文は{_MAX_BODY_LENGTH}文字以内で入力してください。")

    if len(body) < _MIN_BODY_LENGTH:
        return (True, f"問い合わせ本文が短すぎます（{_MIN_BODY_LENGTH}文字未満）。詳細を追記いただくと、より適切な回答が可能です。")

    return (True, "OK")

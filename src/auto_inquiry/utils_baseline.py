from .models import InquiryWithCategory


def count_by_category(inquiries: list[InquiryWithCategory]) -> dict[str, int]:
    """Count the number of inquiries per category.

    Args:
        inquiries: List of InquiryWithCategory objects.

    Returns:
        A dict mapping category string values to their counts.
        Categories with zero inquiries are not included.
    """
    result: dict[str, int] = {}
    for inquiry in inquiries:
        key = inquiry.category.value
        result[key] = result.get(key, 0) + 1
    return result

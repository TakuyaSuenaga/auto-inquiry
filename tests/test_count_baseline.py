from datetime import datetime
from src.auto_inquiry.models import Inquiry, InquiryCategory, InquiryWithCategory
from src.auto_inquiry.utils_baseline import count_by_category


def make_inquiry(id: str, category: InquiryCategory) -> InquiryWithCategory:
    return InquiryWithCategory(
        id=id,
        customer_name="Test User",
        customer_email="test@example.com",
        subject="Test Subject",
        body="Test body",
        received_at=datetime(2024, 1, 1),
        category=category,
        category_confidence=0.9,
    )


def test_empty_list():
    assert count_by_category([]) == {}


def test_single_inquiry():
    inquiries = [make_inquiry("1", InquiryCategory.RETURN)]
    result = count_by_category(inquiries)
    assert result == {"return": 1}


def test_multiple_same_category():
    inquiries = [
        make_inquiry("1", InquiryCategory.SHIPPING),
        make_inquiry("2", InquiryCategory.SHIPPING),
        make_inquiry("3", InquiryCategory.SHIPPING),
    ]
    result = count_by_category(inquiries)
    assert result == {"shipping": 3}


def test_multiple_categories():
    inquiries = [
        make_inquiry("1", InquiryCategory.RETURN),
        make_inquiry("2", InquiryCategory.SHIPPING),
        make_inquiry("3", InquiryCategory.RETURN),
        make_inquiry("4", InquiryCategory.PAYMENT),
        make_inquiry("5", InquiryCategory.SHIPPING),
        make_inquiry("6", InquiryCategory.RETURN),
    ]
    result = count_by_category(inquiries)
    assert result == {"return": 3, "shipping": 2, "payment": 1}


def test_all_categories():
    categories = list(InquiryCategory)
    inquiries = [make_inquiry(str(i), cat) for i, cat in enumerate(categories)]
    result = count_by_category(inquiries)
    assert set(result.keys()) == {cat.value for cat in categories}
    assert all(v == 1 for v in result.values())


def test_returns_string_keys():
    inquiries = [make_inquiry("1", InquiryCategory.ACCOUNT)]
    result = count_by_category(inquiries)
    assert list(result.keys()) == ["account"]
    assert isinstance(list(result.keys())[0], str)

from datetime import datetime
import pytest

from src.auto_inquiry.models import InquiryWithCategory, InquiryCategory
from src.auto_inquiry.utils import count_by_category


def make_inquiry(inquiry_id: str, category: InquiryCategory) -> InquiryWithCategory:
    return InquiryWithCategory(
        id=inquiry_id,
        customer_name="テスト太郎",
        customer_email="test@example.com",
        subject="テスト件名",
        body="テスト本文",
        received_at=datetime(2024, 1, 1),
        category=category,
        category_confidence=0.9,
    )


class TestCountByCategory:
    def test_empty_list_returns_empty_dict(self):
        """空リストを渡すと空dictが返る"""
        result = count_by_category([])
        assert result == {}

    def test_single_inquiry(self):
        """1件のみのリストで、そのカテゴリが件数1で返る"""
        inquiries = [make_inquiry("1", InquiryCategory.SHIPPING)]
        result = count_by_category(inquiries)
        assert result == {"shipping": 1}

    def test_multiple_same_category(self):
        """同一カテゴリの複数件で件数が正しく集計される"""
        inquiries = [
            make_inquiry("1", InquiryCategory.RETURN),
            make_inquiry("2", InquiryCategory.RETURN),
            make_inquiry("3", InquiryCategory.RETURN),
        ]
        result = count_by_category(inquiries)
        assert result == {"return": 3}

    def test_multiple_categories(self):
        """複数カテゴリが混在するリストで各カテゴリの件数が正しく集計される"""
        inquiries = [
            make_inquiry("1", InquiryCategory.SHIPPING),
            make_inquiry("2", InquiryCategory.RETURN),
            make_inquiry("3", InquiryCategory.SHIPPING),
            make_inquiry("4", InquiryCategory.PAYMENT),
            make_inquiry("5", InquiryCategory.RETURN),
            make_inquiry("6", InquiryCategory.SHIPPING),
        ]
        result = count_by_category(inquiries)
        assert result == {
            "shipping": 3,
            "return": 2,
            "payment": 1,
        }

    def test_all_categories(self):
        """全カテゴリが1件ずつある場合にすべてのカテゴリが集計される"""
        inquiries = [
            make_inquiry("1", InquiryCategory.RETURN),
            make_inquiry("2", InquiryCategory.SHIPPING),
            make_inquiry("3", InquiryCategory.PAYMENT),
            make_inquiry("4", InquiryCategory.PRODUCT),
            make_inquiry("5", InquiryCategory.ACCOUNT),
            make_inquiry("6", InquiryCategory.OTHER),
        ]
        result = count_by_category(inquiries)
        assert result == {
            "return": 1,
            "shipping": 1,
            "payment": 1,
            "product": 1,
            "account": 1,
            "other": 1,
        }

    def test_returns_only_present_categories(self):
        """存在しないカテゴリはdictに含まれない"""
        inquiries = [make_inquiry("1", InquiryCategory.ACCOUNT)]
        result = count_by_category(inquiries)
        assert "shipping" not in result
        assert "return" not in result
        assert result.get("account") == 1

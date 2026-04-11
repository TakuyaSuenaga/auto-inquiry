from collections import Counter

from src.auto_inquiry.models import Inquiry, InquiryWithCategory


def count_by_category(inquiries: list[Inquiry]) -> dict[str, int]:
    """問い合わせリストをカテゴリ別に集計して件数を返す。

    Args:
        inquiries: InquiryWithCategory オブジェクトのリスト

    Returns:
        カテゴリ名をキー、件数を値とする辞書。
        存在しないカテゴリはキーに含まれない。
    """
    return dict(
        Counter(
            inquiry.category.value
            for inquiry in inquiries
            if isinstance(inquiry, InquiryWithCategory)
        )
    )

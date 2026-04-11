from datetime import datetime
from enum import Enum
from pydantic import BaseModel


class InquiryCategory(str, Enum):
    # customer_support
    RETURN = "return"           # 返品・交換
    SHIPPING = "shipping"       # 配送・発送
    PAYMENT = "payment"         # 支払い・請求
    PRODUCT = "product"         # 商品・在庫
    ACCOUNT = "account"         # アカウント
    # helpdesk
    IT = "it"                   # IT・システム
    HR = "hr"                   # 人事・労務
    FACILITIES = "facilities"   # 総務・施設
    # common
    OTHER = "other"             # その他


class Inquiry(BaseModel):
    id: str
    customer_name: str
    customer_email: str
    subject: str
    body: str
    received_at: datetime = datetime.now()


class InquiryWithCategory(Inquiry):
    category: InquiryCategory
    category_confidence: float  # 0.0 ~ 1.0


class DraftResponse(BaseModel):
    inquiry_id: str
    category: InquiryCategory
    draft: str
    retrieved_sources: list[str] = []
    generated_at: datetime = datetime.now()

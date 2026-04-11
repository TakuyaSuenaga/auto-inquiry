import json
import os
import uuid
from datetime import datetime

import anthropic
from dotenv import load_dotenv

from .models import (
    DraftResponse,
    Inquiry,
    InquiryCategory,
    InquiryWithCategory,
)
from .prompts import USE_CASE_PROMPTS
from .rag import KnowledgeBase
from .improver import get_current_system_prompt

load_dotenv()

SHOP_NAME = os.getenv("SHOP_NAME", "サンプルショップ")
MODEL = "claude-haiku-4-5-20251001"  # 分類はHaikuで十分、コスト効率優先


class InquiryPipeline:
    def __init__(self, use_rag: bool = True, use_case: str = "customer_support"):
        self.client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.use_rag = use_rag
        self.use_case = use_case
        self._prompts = USE_CASE_PROMPTS[use_case]
        if use_rag:
            self.kb = KnowledgeBase(use_case=use_case)
            self.kb.build()

    def classify(self, inquiry: Inquiry) -> InquiryWithCategory:
        prompt = self._prompts["classification"].format(
            subject=inquiry.subject,
            body=inquiry.body,
        )
        message = self.client.messages.create(
            model=MODEL,
            max_tokens=100,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        # マークダウンのコードブロックを除去
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        parsed = json.loads(raw)
        return InquiryWithCategory(
            **inquiry.model_dump(),
            category=InquiryCategory(parsed["category"]),
            category_confidence=float(parsed["confidence"]),
        )

    def generate_draft(self, inquiry: InquiryWithCategory) -> DraftResponse:
        # customer_support のみプロンプト改善を適用。他はデフォルトプロンプトを使用。
        if self.use_case == "customer_support":
            base_system = get_current_system_prompt()
        else:
            base_system = self._prompts["system"]
        system = base_system.replace("{{shop_name}}", SHOP_NAME)

        # RAGで関連情報を検索
        context = ""
        retrieved_sources = []
        if self.use_rag:
            query = f"{inquiry.subject} {inquiry.body}"
            chunks = self.kb.retrieve(query, k=3)
            context = self.kb.format_context(chunks)
            retrieved_sources = [c["source"] for c in chunks]

        prompt = self._prompts["response"].format(
            category=inquiry.category.value,
            customer_name=inquiry.customer_name,
            subject=inquiry.subject,
            body=inquiry.body,
            context=context,
        )
        message = self.client.messages.create(
            model=MODEL,
            max_tokens=1000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return DraftResponse(
            inquiry_id=inquiry.id,
            category=inquiry.category,
            draft=message.content[0].text.strip(),
            retrieved_sources=retrieved_sources,
        )

    def run(self, inquiry: Inquiry) -> tuple[InquiryWithCategory, DraftResponse]:
        categorized = self.classify(inquiry)
        draft = self.generate_draft(categorized)
        return categorized, draft


def make_inquiry(customer_name: str, customer_email: str, subject: str, body: str) -> Inquiry:
    return Inquiry(
        id=str(uuid.uuid4()),
        customer_name=customer_name,
        customer_email=customer_email,
        subject=subject,
        body=body,
        received_at=datetime.now(),
    )

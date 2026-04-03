"""フェーズ1デモ: 問い合わせ → 分類 → 回答草案生成"""
import json
from pathlib import Path

from src.auto_inquiry.pipeline import InquiryPipeline, make_inquiry


def print_separator():
    print("\n" + "=" * 60 + "\n")


def main():
    pipeline = InquiryPipeline()
    samples = json.loads(Path("data/sample_inquiries.json").read_text())

    for i, sample in enumerate(samples, 1):
        print_separator()
        print(f"【問い合わせ {i}】")
        print(f"  顧客: {sample['customer_name']} <{sample['customer_email']}>")
        print(f"  件名: {sample['subject']}")
        print(f"  本文: {sample['body']}")

        inquiry = make_inquiry(**sample)
        categorized, draft = pipeline.run(inquiry)

        print(f"\n▶ 分類結果: {categorized.category.value} (確信度: {categorized.category_confidence:.0%})")
        if draft.retrieved_sources:
            print(f"▶ 参照ドキュメント: {', '.join(draft.retrieved_sources)}")
        print(f"\n▶ 回答草案:\n{draft.draft}")

    print_separator()
    print("デモ完了")


if __name__ == "__main__":
    main()

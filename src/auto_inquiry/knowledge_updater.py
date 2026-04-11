"""承認済みQ&AをRAG知識ベースに反映するモジュール"""
from pathlib import Path

from .rag import KnowledgeBase, KNOWLEDGE_BASE_ROOT
from .storage import get_approved_with_edits


def get_resolved_cases_markdown(cases: list[dict]) -> str:
    """承認済みQ&AのリストをMarkdown形式の文字列に変換する"""
    if not cases:
        return ""

    parts = []
    for case in cases:
        parts.append(
            f"## [{case['category']}] {case['subject']}\n\n"
            f"**質問:**\n{case['body']}\n\n"
            f"**回答:**\n{case['final_response']}\n"
        )
    return "\n---\n\n".join(parts)


def append_to_resolved_cases(
    cases: list[dict],
    file_path: Path | None = None,
    use_case: str = "customer_support",
) -> int:
    if file_path is None:
        file_path = KNOWLEDGE_BASE_ROOT / use_case / "resolved_cases.md"
    """承認済みQ&AをMarkdownファイルに追記する。追記した件数を返す。"""
    if not cases:
        return 0

    md = get_resolved_cases_markdown(cases)

    with file_path.open("a", encoding="utf-8") as f:
        f.write("\n" + md + "\n")

    return len(cases)


def update_knowledge_base(use_case: str = "customer_support") -> dict:
    """承認済みQ&Aを知識ベースファイルに追記し、ChromaDBを再インデックスする。

    Args:
        use_case: 対象のユースケース（"customer_support" | "helpdesk"）

    Returns:
        {"appended": 追記した件数, "indexed": インデックスしたチャンク数}
    """
    cases = get_approved_with_edits()
    appended = append_to_resolved_cases(cases, use_case=use_case)

    kb = KnowledgeBase(use_case=use_case)
    indexed = kb.build(force=True)

    return {"appended": appended, "indexed": indexed}

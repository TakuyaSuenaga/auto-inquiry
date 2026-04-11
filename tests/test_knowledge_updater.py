"""RAG知識ベース自動更新のテスト"""
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.auto_inquiry.knowledge_updater import (
    append_to_resolved_cases,
    get_resolved_cases_markdown,
    update_knowledge_base,
)

SAMPLE_CASES = [
    {
        "subject": "返品したい",
        "body": "先日購入した商品を返品したいのですが、手続きを教えてください。",
        "category": "return",
        "draft": "返品についてのご案内です…",
        "final_response": "ご購入から30日以内であれば返品を承ります。",
    },
    {
        "subject": "配送が遅い",
        "body": "注文から5日経つのにまだ届きません。",
        "category": "shipping",
        "draft": "配送状況をご確認ください…",
        "final_response": "大変申し訳ございません。配送状況を確認し、ご連絡いたします。",
    },
]


class TestGetResolvedCasesMarkdown:
    def test_formats_cases_as_markdown(self):
        md = get_resolved_cases_markdown(SAMPLE_CASES)
        assert "返品したい" in md
        assert "ご購入から30日以内であれば返品を承ります。" in md
        assert "配送が遅い" in md
        assert "大変申し訳ございません。" in md

    def test_includes_category(self):
        md = get_resolved_cases_markdown(SAMPLE_CASES)
        assert "return" in md or "shipping" in md

    def test_empty_list_returns_empty_string(self):
        assert get_resolved_cases_markdown([]) == ""

    def test_single_case_structure(self):
        md = get_resolved_cases_markdown([SAMPLE_CASES[0]])
        # 見出し・質問・回答が含まれること
        assert "##" in md
        assert SAMPLE_CASES[0]["subject"] in md
        assert SAMPLE_CASES[0]["final_response"] in md


class TestAppendToResolvedCases:
    def test_creates_file_if_not_exists(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "resolved_cases.md"
            assert not path.exists()
            count = append_to_resolved_cases(SAMPLE_CASES, path)
            assert path.exists()
            assert count == 2

    def test_appends_to_existing_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "resolved_cases.md"
            path.write_text("# 既存コンテンツ\n", encoding="utf-8")
            append_to_resolved_cases(SAMPLE_CASES[:1], path)
            content = path.read_text(encoding="utf-8")
            assert "既存コンテンツ" in content
            assert "返品したい" in content

    def test_empty_cases_returns_zero(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "resolved_cases.md"
            count = append_to_resolved_cases([], path)
            assert count == 0
            assert not path.exists()

    def test_returns_appended_count(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "resolved_cases.md"
            count = append_to_resolved_cases(SAMPLE_CASES, path)
            assert count == len(SAMPLE_CASES)


class TestUpdateKnowledgeBase:
    def test_calls_get_approved_with_edits(self):
        with patch("src.auto_inquiry.knowledge_updater.get_approved_with_edits") as mock_get, \
             patch("src.auto_inquiry.knowledge_updater.KnowledgeBase") as mock_kb_cls, \
             patch("src.auto_inquiry.knowledge_updater.append_to_resolved_cases") as mock_append:
            mock_get.return_value = SAMPLE_CASES
            mock_append.return_value = 2
            mock_kb = MagicMock()
            mock_kb.build.return_value = 10
            mock_kb_cls.return_value = mock_kb

            result = update_knowledge_base()

            mock_get.assert_called_once()
            mock_append.assert_called_once()

    def test_calls_kb_build_with_force(self):
        with patch("src.auto_inquiry.knowledge_updater.get_approved_with_edits") as mock_get, \
             patch("src.auto_inquiry.knowledge_updater.KnowledgeBase") as mock_kb_cls, \
             patch("src.auto_inquiry.knowledge_updater.append_to_resolved_cases") as mock_append:
            mock_get.return_value = SAMPLE_CASES
            mock_append.return_value = 2
            mock_kb = MagicMock()
            mock_kb.build.return_value = 10
            mock_kb_cls.return_value = mock_kb

            update_knowledge_base()

            mock_kb.build.assert_called_once_with(force=True)

    def test_returns_result_dict(self):
        with patch("src.auto_inquiry.knowledge_updater.get_approved_with_edits") as mock_get, \
             patch("src.auto_inquiry.knowledge_updater.KnowledgeBase") as mock_kb_cls, \
             patch("src.auto_inquiry.knowledge_updater.append_to_resolved_cases") as mock_append:
            mock_get.return_value = SAMPLE_CASES
            mock_append.return_value = 2
            mock_kb = MagicMock()
            mock_kb.build.return_value = 10
            mock_kb_cls.return_value = mock_kb

            result = update_knowledge_base()

            assert result["appended"] == 2
            assert result["indexed"] == 10

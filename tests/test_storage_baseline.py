"""Tests for StorageManager.get_avg_response_length()"""
import json
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

from src.auto_inquiry.storage import StorageManager


def _create_db(db_path: Path) -> None:
    """Create the minimal schema needed for the tests."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS inquiries (
            id TEXT PRIMARY KEY,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            received_at TEXT NOT NULL,
            category TEXT,
            category_confidence REAL,
            status TEXT NOT NULL DEFAULT 'pending'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS drafts (
            inquiry_id TEXT PRIMARY KEY,
            draft TEXT NOT NULL,
            retrieved_sources TEXT NOT NULL DEFAULT '[]',
            generated_at TEXT NOT NULL,
            final_response TEXT,
            FOREIGN KEY (inquiry_id) REFERENCES inquiries(id)
        )
    """)
    conn.commit()
    conn.close()


def _insert_draft(db_path: Path, inquiry_id: str, draft: str, final_response: str | None) -> None:
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO drafts (inquiry_id, draft, retrieved_sources, generated_at, final_response) VALUES (?, ?, '[]', ?, ?)",
        (inquiry_id, draft, datetime.now().isoformat(), final_response),
    )
    conn.commit()
    conn.close()


class TestGetAvgResponseLengthNoDb:
    def test_returns_zero_when_db_does_not_exist(self, tmp_path):
        db_path = tmp_path / "nonexistent.db"
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert result == 0.0


class TestGetAvgResponseLengthEmptyDb:
    def test_returns_zero_when_no_drafts(self, tmp_path):
        db_path = tmp_path / "test.db"
        _create_db(db_path)
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert result == 0.0

    def test_returns_zero_when_all_final_responses_are_null(self, tmp_path):
        db_path = tmp_path / "test.db"
        _create_db(db_path)
        _insert_draft(db_path, "inq-1", "draft text", None)
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert result == 0.0


class TestGetAvgResponseLengthWithData:
    def test_returns_correct_avg_for_single_response(self, tmp_path):
        db_path = tmp_path / "test.db"
        _create_db(db_path)
        response = "Hello world"  # 11 chars
        _insert_draft(db_path, "inq-1", "draft", response)
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert result == float(len(response))

    def test_returns_correct_avg_for_multiple_responses(self, tmp_path):
        db_path = tmp_path / "test.db"
        _create_db(db_path)
        responses = ["abc", "abcdef", "abcdefghi"]  # 3, 6, 9 chars => avg 6.0
        for i, r in enumerate(responses):
            _insert_draft(db_path, f"inq-{i}", "draft", r)
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert result == pytest.approx(6.0)

    def test_ignores_null_final_responses_in_avg(self, tmp_path):
        db_path = tmp_path / "test.db"
        _create_db(db_path)
        _insert_draft(db_path, "inq-1", "draft", "aaa")   # 3 chars
        _insert_draft(db_path, "inq-2", "draft", None)     # should be ignored
        _insert_draft(db_path, "inq-3", "draft", "aaaaaa")  # 6 chars => avg = 4.5
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert result == pytest.approx(4.5)

    def test_returns_float_type(self, tmp_path):
        db_path = tmp_path / "test.db"
        _create_db(db_path)
        _insert_draft(db_path, "inq-1", "draft", "hello")
        manager = StorageManager(db_path=db_path)
        result = manager.get_avg_response_length()
        assert isinstance(result, float)

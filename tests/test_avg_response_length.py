"""StorageManager.get_avg_response_length() のテスト"""
import sqlite3
import tempfile
from pathlib import Path

import pytest

from src.auto_inquiry.storage import StorageManager


@pytest.fixture
def manager(tmp_path):
    """一時DBを使ったStorageManagerを返す"""
    db_path = tmp_path / "test.db"
    m = StorageManager(db_path=db_path)
    m.init_db()
    return m


def test_no_approved_responses_returns_zero(manager):
    """承認済み回答がない場合は0.0を返す"""
    result = manager.get_avg_response_length()
    assert result == 0.0


def test_single_approved_response(manager):
    """承認済み回答が1件の場合はその文字数を返す"""
    manager._insert_approved_draft("inq-1", final_response="Hello World")
    result = manager.get_avg_response_length()
    assert result == float(len("Hello World"))


def test_multiple_approved_responses(manager):
    """承認済み回答が複数の場合は平均文字数を返す"""
    manager._insert_approved_draft("inq-1", final_response="abc")       # 3文字
    manager._insert_approved_draft("inq-2", final_response="abcde")     # 5文字
    result = manager.get_avg_response_length()
    assert result == 4.0  # (3 + 5) / 2


def test_ignores_unapproved_drafts(manager):
    """final_responseがNULLの草案は集計対象外"""
    manager._insert_draft_only("inq-1")   # final_response = NULL
    result = manager.get_avg_response_length()
    assert result == 0.0


def test_returns_float(manager):
    """戻り値の型はfloat"""
    result = manager.get_avg_response_length()
    assert isinstance(result, float)


def test_no_db_returns_zero(tmp_path):
    """DBが存在しない場合（未初期化）は0.0を返す"""
    db_path = tmp_path / "nonexistent.db"
    manager = StorageManager(db_path=db_path)
    # init_db() を呼ばずに使う
    result = manager.get_avg_response_length()
    assert result == 0.0

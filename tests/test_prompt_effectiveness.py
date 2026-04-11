"""StorageManager.get_prompt_effectiveness() のテスト"""
import pytest

from src.auto_inquiry.storage import StorageManager


@pytest.fixture
def manager(tmp_path):
    m = StorageManager(db_path=tmp_path / "test.db")
    m.init_db()
    return m


class TestNoVersions:
    def test_returns_one_default_window(self, manager):
        result = manager.get_prompt_effectiveness()
        assert len(result) == 1
        assert result[0]["version_id"] is None
        assert result[0]["label"] == "デフォルト"

    def test_default_window_has_zero_counts(self, manager):
        result = manager.get_prompt_effectiveness()
        assert result[0]["approved"] == 0
        assert result[0]["edited"] == 0
        assert result[0]["edit_rate"] is None

    def test_counts_all_drafts_in_default_window(self, manager):
        manager._insert_approved_draft_at("inq-1", "草案A", "最終A", "2024-01-01T10:00:00")
        manager._insert_approved_draft_at("inq-2", "草案B", "草案B", "2024-01-02T10:00:00")
        result = manager.get_prompt_effectiveness()
        assert result[0]["approved"] == 2
        assert result[0]["edited"] == 1  # inq-1 のみ編集あり


class TestOneVersion:
    def test_returns_two_windows(self, manager):
        manager._insert_prompt_version_at("v1 prompt", "2024-06-01T00:00:00")
        result = manager.get_prompt_effectiveness()
        assert len(result) == 2
        assert result[0]["label"] == "デフォルト"
        assert result[1]["label"] == "v1"

    def test_default_window_covers_before_version(self, manager):
        manager._insert_prompt_version_at("v1 prompt", "2024-06-01T00:00:00")
        manager._insert_approved_draft_at("inq-1", "草案", "最終", "2024-05-01T00:00:00")  # 前
        manager._insert_approved_draft_at("inq-2", "草案", "最終", "2024-07-01T00:00:00")  # 後
        result = manager.get_prompt_effectiveness()
        assert result[0]["approved"] == 1  # デフォルト: inq-1 のみ
        assert result[1]["approved"] == 1  # v1: inq-2 のみ

    def test_version_boundary_is_inclusive(self, manager):
        """created_at と同時刻の草案はバージョン側に含まれる"""
        ts = "2024-06-01T00:00:00"
        manager._insert_prompt_version_at("v1 prompt", ts)
        manager._insert_approved_draft_at("inq-1", "草案", "最終", ts)
        result = manager.get_prompt_effectiveness()
        assert result[0]["approved"] == 0  # デフォルト: 0件
        assert result[1]["approved"] == 1  # v1: inq-1 が含まれる

    def test_edit_rate_calculated_correctly(self, manager):
        manager._insert_prompt_version_at("v1 prompt", "2024-06-01T00:00:00")
        # v1 ウィンドウに草案を3件: 編集あり2件、なし1件
        manager._insert_approved_draft_at("inq-1", "草案X", "修正X", "2024-07-01T00:00:00")
        manager._insert_approved_draft_at("inq-2", "草案Y", "修正Y", "2024-07-02T00:00:00")
        manager._insert_approved_draft_at("inq-3", "草案Z", "草案Z", "2024-07-03T00:00:00")
        result = manager.get_prompt_effectiveness()
        v1 = result[1]
        assert v1["approved"] == 3
        assert v1["edited"] == 2
        assert v1["edit_rate"] == pytest.approx(0.67)


class TestMultipleVersions:
    def test_returns_correct_number_of_windows(self, manager):
        manager._insert_prompt_version_at("v1", "2024-03-01T00:00:00")
        manager._insert_prompt_version_at("v2", "2024-06-01T00:00:00")
        manager._insert_prompt_version_at("v3", "2024-09-01T00:00:00")
        result = manager.get_prompt_effectiveness()
        assert len(result) == 4  # デフォルト + v1 + v2 + v3

    def test_each_draft_counted_in_correct_window(self, manager):
        manager._insert_prompt_version_at("v1", "2024-04-01T00:00:00")
        manager._insert_prompt_version_at("v2", "2024-07-01T00:00:00")
        # デフォルト期間
        manager._insert_approved_draft_at("inq-1", "草案", "最終", "2024-01-01T00:00:00")
        # v1 期間
        manager._insert_approved_draft_at("inq-2", "草案", "最終", "2024-05-01T00:00:00")
        manager._insert_approved_draft_at("inq-3", "草案", "最終", "2024-06-01T00:00:00")
        # v2 期間
        manager._insert_approved_draft_at("inq-4", "草案", "最終", "2024-08-01T00:00:00")
        result = manager.get_prompt_effectiveness()
        assert result[0]["approved"] == 1  # デフォルト
        assert result[1]["approved"] == 2  # v1
        assert result[2]["approved"] == 1  # v2

    def test_improvement_reason_included(self, manager):
        with manager._get_conn() as conn:
            conn.execute(
                "INSERT INTO prompt_versions (content, improvement_reason, created_at, is_active) VALUES (?, ?, ?, 0)",
                ("prompt", "敬語が足りなかったため改善", "2024-04-01T00:00:00"),
            )
        result = manager.get_prompt_effectiveness()
        assert result[1]["improvement_reason"] == "敬語が足りなかったため改善"


class TestNoDb:
    def test_returns_empty_list_when_db_missing(self, tmp_path):
        manager = StorageManager(db_path=tmp_path / "nonexistent.db")
        result = manager.get_prompt_effectiveness()
        assert result == []

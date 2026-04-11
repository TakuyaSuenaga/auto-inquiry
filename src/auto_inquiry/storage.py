"""SQLiteによる問い合わせ・草案の永続化"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .models import DraftResponse, Inquiry, InquiryCategory, InquiryWithCategory

DB_PATH = Path(__file__).parent.parent.parent / "data" / "inquiries.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS prompt_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                improvement_reason TEXT,
                created_at TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)


def save_inquiry(inquiry: InquiryWithCategory) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO inquiries
            (id, customer_name, customer_email, subject, body, received_at, category, category_confidence, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                inquiry.id,
                inquiry.customer_name,
                inquiry.customer_email,
                inquiry.subject,
                inquiry.body,
                inquiry.received_at.isoformat(),
                inquiry.category.value,
                inquiry.category_confidence,
            ),
        )


def save_draft(draft: DraftResponse) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO drafts
            (inquiry_id, draft, retrieved_sources, generated_at)
            VALUES (?, ?, ?, ?)
            """,
            (
                draft.inquiry_id,
                draft.draft,
                json.dumps(draft.retrieved_sources, ensure_ascii=False),
                draft.generated_at.isoformat(),
            ),
        )


def list_inquiries() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM inquiries ORDER BY received_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_inquiry(inquiry_id: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM inquiries WHERE id = ?", (inquiry_id,)
        ).fetchone()
    return dict(row) if row else None


def get_draft(inquiry_id: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM drafts WHERE inquiry_id = ?", (inquiry_id,)
        ).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["retrieved_sources"] = json.loads(d["retrieved_sources"])
    return d


def approve_draft(inquiry_id: str, final_response: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE drafts SET final_response = ? WHERE inquiry_id = ?",
            (final_response, inquiry_id),
        )
        conn.execute(
            "UPDATE inquiries SET status = 'approved' WHERE id = ?",
            (inquiry_id,),
        )


def reject_inquiry(inquiry_id: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE inquiries SET status = 'rejected' WHERE id = ?",
            (inquiry_id,),
        )


# --- フィードバック・統計 ---

def get_feedback_stats() -> dict:
    """承認率・編集率・却下率を集計する"""
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM inquiries").fetchone()[0]
        approved = conn.execute(
            "SELECT COUNT(*) FROM inquiries WHERE status='approved'"
        ).fetchone()[0]
        rejected = conn.execute(
            "SELECT COUNT(*) FROM inquiries WHERE status='rejected'"
        ).fetchone()[0]
        # 承認済みのうち、草案から編集されたもの
        edited = conn.execute(
            "SELECT COUNT(*) FROM drafts WHERE final_response IS NOT NULL AND final_response != draft"
        ).fetchone()[0]
    return {
        "total": total,
        "approved": approved,
        "rejected": rejected,
        "pending": total - approved - rejected,
        "edited": edited,
        "edit_rate": round(edited / approved, 2) if approved > 0 else 0,
    }


def get_approved_with_edits(limit: int = 20) -> list[dict]:
    """草案が編集されて承認されたケースを返す（改善分析用）"""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT i.subject, i.body, i.category, d.draft, d.final_response
            FROM inquiries i
            JOIN drafts d ON i.id = d.inquiry_id
            WHERE i.status = 'approved'
              AND d.final_response IS NOT NULL
              AND d.final_response != d.draft
            ORDER BY i.received_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


# --- プロンプトバージョン管理 ---

def save_prompt_version(content: str, improvement_reason: str) -> int:
    """新しいプロンプトバージョンを保存し、アクティブにする"""
    with get_conn() as conn:
        conn.execute("UPDATE prompt_versions SET is_active = 0")
        cur = conn.execute(
            """
            INSERT INTO prompt_versions (content, improvement_reason, created_at, is_active)
            VALUES (?, ?, ?, 1)
            """,
            (content, improvement_reason, datetime.now().isoformat()),
        )
        return cur.lastrowid


def deactivate_all_prompts() -> None:
    """全プロンプトバージョンのアクティブフラグを落とす（ユースケース切り替え時に使用）"""
    with get_conn() as conn:
        conn.execute("UPDATE prompt_versions SET is_active = 0")


def get_active_prompt() -> dict | None:
    """現在アクティブなプロンプトを返す"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM prompt_versions WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def get_setting(key: str) -> str | None:
    """設定値を取得する"""
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def save_setting(key: str, value: str) -> None:
    """設定値を保存する"""
    with get_conn() as conn:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))


def get_prompt_effectiveness() -> list[dict]:
    """プロンプトバージョンごとの効果測定データを返す（モジュールレベルラッパー）"""
    return StorageManager(DB_PATH).get_prompt_effectiveness()


def list_prompt_versions() -> list[dict]:
    """プロンプトバージョン履歴を返す"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM prompt_versions ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


class StorageManager:
    """StorageManagerクラス: DBパスを受け取り、DB操作を提供する"""

    def __init__(self, db_path: str | Path = DB_PATH) -> None:
        self.db_path = Path(db_path)

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self) -> None:
        """テーブルを初期化する"""
        with self._get_conn() as conn:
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
            conn.execute("""
                CREATE TABLE IF NOT EXISTS prompt_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    improvement_reason TEXT,
                    created_at TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

    def get_prompt_effectiveness(self) -> list[dict]:
        """プロンプトバージョンごとの効果測定データを返す。

        プロンプトバージョンの created_at を境界として時間ウィンドウを分割し、
        各ウィンドウ内で生成された草案の承認数・編集数・編集率を返す。

        Returns:
            [
                {
                    "version_id": int | None,   # None = デフォルトプロンプト
                    "label": str,               # "デフォルト" or "v{id}"
                    "improvement_reason": str | None,
                    "approved": int,
                    "edited": int,
                    "edit_rate": float | None,  # 承認0件の場合は None
                },
                ...
            ]
        """
        if not self.db_path.exists():
            return []
        try:
            with self._get_conn() as conn:
                versions = conn.execute(
                    "SELECT id, improvement_reason, created_at FROM prompt_versions ORDER BY id ASC"
                ).fetchall()
                versions = [dict(v) for v in versions]

                windows: list[dict] = []
                if versions:
                    windows.append({
                        "version_id": None,
                        "label": "デフォルト",
                        "improvement_reason": None,
                        "from_dt": None,
                        "to_dt": versions[0]["created_at"],
                    })
                    for i, v in enumerate(versions):
                        to_dt = versions[i + 1]["created_at"] if i + 1 < len(versions) else None
                        windows.append({
                            "version_id": v["id"],
                            "label": f"v{v['id']}",
                            "improvement_reason": v["improvement_reason"],
                            "from_dt": v["created_at"],
                            "to_dt": to_dt,
                        })
                else:
                    windows.append({
                        "version_id": None,
                        "label": "デフォルト",
                        "improvement_reason": None,
                        "from_dt": None,
                        "to_dt": None,
                    })

                results = []
                for w in windows:
                    conditions = ["d.final_response IS NOT NULL"]
                    params: list = []
                    if w["from_dt"]:
                        conditions.append("d.generated_at >= ?")
                        params.append(w["from_dt"])
                    if w["to_dt"]:
                        conditions.append("d.generated_at < ?")
                        params.append(w["to_dt"])
                    where = " AND ".join(conditions)

                    approved = conn.execute(
                        f"SELECT COUNT(*) FROM drafts d WHERE {where}", params
                    ).fetchone()[0]
                    edited = conn.execute(
                        f"SELECT COUNT(*) FROM drafts d WHERE {where} AND d.final_response != d.draft",
                        params,
                    ).fetchone()[0]

                    results.append({
                        "version_id": w["version_id"],
                        "label": w["label"],
                        "improvement_reason": w["improvement_reason"],
                        "approved": approved,
                        "edited": edited,
                        "edit_rate": round(edited / approved, 2) if approved > 0 else None,
                    })
                return results
        except sqlite3.OperationalError:
            return []

    def get_avg_response_length(self) -> float:
        """承認済み回答の平均文字数を返す。DBがない場合は0.0を返す。"""
        if not self.db_path.exists():
            return 0.0
        try:
            with self._get_conn() as conn:
                row = conn.execute(
                    """
                    SELECT AVG(LENGTH(final_response))
                    FROM drafts
                    WHERE final_response IS NOT NULL
                    """
                ).fetchone()
        except sqlite3.OperationalError:
            return 0.0
        value = row[0]
        return float(value) if value is not None else 0.0

    # --- テスト用ヘルパー ---

    def _insert_prompt_version_at(self, content: str, created_at: str) -> int:
        """テスト用: 指定した created_at でプロンプトバージョンを挿入する"""
        with self._get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO prompt_versions (content, improvement_reason, created_at, is_active) VALUES (?, '', ?, 0)",
                (content, created_at),
            )
            return cur.lastrowid

    def _insert_approved_draft_at(
        self, inquiry_id: str, draft: str, final_response: str, generated_at: str
    ) -> None:
        """テスト用: 指定した generated_at で承認済み草案を挿入する"""
        with self._get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO drafts (inquiry_id, draft, generated_at, final_response) VALUES (?, ?, ?, ?)",
                (inquiry_id, draft, generated_at, final_response),
            )

    def _insert_approved_draft(self, inquiry_id: str, final_response: str) -> None:
        """テスト用: 承認済み草案を直接挿入する"""
        with self._get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO drafts (inquiry_id, draft, generated_at, final_response) VALUES (?, '', datetime('now'), ?)",
                (inquiry_id, final_response),
            )

    def _insert_draft_only(self, inquiry_id: str) -> None:
        """テスト用: final_responseなし（未承認）の草案を挿入する"""
        with self._get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO drafts (inquiry_id, draft, generated_at) VALUES (?, 'draft text', datetime('now'))",
                (inquiry_id,),
            )

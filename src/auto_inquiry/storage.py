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


def get_active_prompt() -> dict | None:
    """現在アクティブなプロンプトを返す"""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM prompt_versions WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def list_prompt_versions() -> list[dict]:
    """プロンプトバージョン履歴を返す"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM prompt_versions ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]

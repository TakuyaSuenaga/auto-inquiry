"""FastAPI レビューサーバー"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import storage
from .pipeline import InquiryPipeline, make_inquiry
from . import improver
from . import knowledge_updater
from .config import load_config
from .channels.email import IMAPEmailAdapter

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"

pipeline: InquiryPipeline = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline
    storage.init_db()
    config = load_config()
    pipeline = InquiryPipeline(use_rag=True, use_case=config.use_case)
    yield


app = FastAPI(title="Auto Inquiry Review", lifespan=lifespan)


# --- HTML UI ---

@app.get("/", response_class=HTMLResponse)
def index():
    return (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")


# --- API ---

class InquiryInput(BaseModel):
    customer_name: str
    customer_email: str
    subject: str
    body: str


class ApproveInput(BaseModel):
    final_response: str


@app.post("/api/inquiries")
def submit_inquiry(data: InquiryInput):
    """問い合わせを受け付けてAI草案を生成する"""
    inquiry = make_inquiry(
        customer_name=data.customer_name,
        customer_email=data.customer_email,
        subject=data.subject,
        body=data.body,
    )
    categorized, draft = pipeline.run(inquiry)
    storage.save_inquiry(categorized)
    storage.save_draft(draft)
    return {"inquiry_id": inquiry.id, "category": categorized.category.value}


@app.get("/api/inquiries")
def list_inquiries():
    """問い合わせ一覧を返す"""
    return storage.list_inquiries()


@app.get("/api/inquiries/{inquiry_id}")
def get_inquiry(inquiry_id: str):
    """問い合わせ詳細と草案を返す"""
    inquiry = storage.get_inquiry(inquiry_id)
    if not inquiry:
        raise HTTPException(status_code=404, detail="Not found")
    draft = storage.get_draft(inquiry_id)
    return {"inquiry": inquiry, "draft": draft}


@app.post("/api/inquiries/{inquiry_id}/approve")
def approve(inquiry_id: str, data: ApproveInput):
    """草案を承認して送信済みにする"""
    if not storage.get_inquiry(inquiry_id):
        raise HTTPException(status_code=404, detail="Not found")
    storage.approve_draft(inquiry_id, data.final_response)
    return {"status": "approved"}


@app.post("/api/inquiries/{inquiry_id}/reject")
def reject(inquiry_id: str):
    """問い合わせを却下する"""
    if not storage.get_inquiry(inquiry_id):
        raise HTTPException(status_code=404, detail="Not found")
    storage.reject_inquiry(inquiry_id)
    return {"status": "rejected"}


# --- 自己改善 API ---

@app.get("/api/stats")
def get_stats():
    """フィードバック統計を返す"""
    return storage.get_feedback_stats()


@app.post("/api/improve")
def run_improvement():
    """編集履歴を分析してプロンプトを改善する"""
    result = improver.analyze_and_improve()
    return result


@app.get("/api/prompt/effectiveness")
def get_prompt_effectiveness():
    """プロンプトバージョンごとの効果測定（編集率の推移）を返す"""
    return storage.get_prompt_effectiveness()


@app.get("/api/prompt/versions")
def get_prompt_versions():
    """プロンプトバージョン履歴を返す"""
    return storage.list_prompt_versions()


@app.get("/api/prompt/active")
def get_active_prompt():
    """現在アクティブなプロンプトを返す"""
    active = storage.get_active_prompt()
    return active or {"content": improver.SYSTEM_PROMPT, "is_active": 1, "id": None}


# --- メール設定 API ---

class EmailSettingsInput(BaseModel):
    imap_host: str
    imap_port: int
    imap_username: str
    imap_password: str = ""  # 空の場合は既存のパスワードを維持


@app.get("/api/settings/email")
def get_email_settings():
    """メール（IMAP）設定を返す。パスワードは保存済みかどうかのみ返す。"""
    return {
        "imap_host": storage.get_setting("imap_host") or os.getenv("IMAP_HOST", "imap.gmail.com"),
        "imap_port": int(storage.get_setting("imap_port") or os.getenv("IMAP_PORT", "993")),
        "imap_username": storage.get_setting("imap_username") or os.getenv("IMAP_USERNAME", ""),
        "has_password": bool(storage.get_setting("imap_password") or os.getenv("IMAP_PASSWORD", "")),
    }


@app.post("/api/settings/email")
def save_email_settings(data: EmailSettingsInput):
    """メール（IMAP）設定を保存する"""
    storage.save_setting("imap_host", data.imap_host)
    storage.save_setting("imap_port", str(data.imap_port))
    storage.save_setting("imap_username", data.imap_username)
    if data.imap_password:
        storage.save_setting("imap_password", data.imap_password)
    return {"status": "saved"}


@app.post("/api/fetch-emails")
def fetch_emails():
    """IMAPサーバーから未読メールを取得してパイプラインを実行する"""
    host = storage.get_setting("imap_host") or os.getenv("IMAP_HOST")
    port_str = storage.get_setting("imap_port") or os.getenv("IMAP_PORT", "993")
    username = storage.get_setting("imap_username") or os.getenv("IMAP_USERNAME")
    password = storage.get_setting("imap_password") or os.getenv("IMAP_PASSWORD")

    adapter = IMAPEmailAdapter(
        host=host,
        port=int(port_str) if port_str else None,
        username=username,
        password=password,
    )
    try:
        inquiries = adapter.fetch()
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))

    results = []
    for inquiry in inquiries:
        categorized, draft = pipeline.run(inquiry)
        storage.save_inquiry(categorized)
        storage.save_draft(draft)
        results.append({"inquiry_id": inquiry.id, "subject": inquiry.subject})

    return {"fetched": len(results), "inquiries": results}


@app.post("/api/update-knowledge")
def update_knowledge():
    """承認済みQ&Aを知識ベースに追記してChromaDBを再インデックスする"""
    config = load_config()
    result = knowledge_updater.update_knowledge_base(use_case=config.use_case)
    return result

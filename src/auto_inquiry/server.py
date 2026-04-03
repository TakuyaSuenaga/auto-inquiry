"""FastAPI レビューサーバー"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import storage
from .pipeline import InquiryPipeline, make_inquiry
from . import improver

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"

pipeline: InquiryPipeline = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline
    storage.init_db()
    pipeline = InquiryPipeline(use_rag=True)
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


@app.get("/api/prompt/versions")
def get_prompt_versions():
    """プロンプトバージョン履歴を返す"""
    return storage.list_prompt_versions()


@app.get("/api/prompt/active")
def get_active_prompt():
    """現在アクティブなプロンプトを返す"""
    active = storage.get_active_prompt()
    return active or {"content": improver.SYSTEM_PROMPT, "is_active": 1, "id": None}

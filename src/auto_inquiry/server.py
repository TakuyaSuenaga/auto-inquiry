"""FastAPI レビューサーバー"""
import json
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
from .channels.email import IMAPEmailAdapter, SMTPEmailSender

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates"
SAMPLE_INQUIRIES_PATH = Path(__file__).parent.parent.parent / "data" / "sample_inquiries.json"
VALID_USE_CASES = ("customer_support", "helpdesk")

pipeline: InquiryPipeline = None


def _init_pipeline(use_case: str) -> InquiryPipeline:
    return InquiryPipeline(use_rag=True, use_case=use_case)


def _seed_sample_data() -> None:
    """DBが空のときだけ sample_inquiries.json をパイプラインに通してDBに投入する"""
    if storage.list_inquiries():
        return
    if not SAMPLE_INQUIRIES_PATH.exists():
        return
    samples = json.loads(SAMPLE_INQUIRIES_PATH.read_text(encoding="utf-8"))
    for sample in samples:
        inquiry = make_inquiry(**sample)
        categorized, draft = pipeline.run(inquiry)
        storage.save_inquiry(categorized)
        storage.save_draft(draft)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline
    storage.init_db()
    config = load_config()
    # DB設定を優先、なければ config.yaml の値を使う
    use_case = storage.get_setting("use_case") or config.use_case
    pipeline = _init_pipeline(use_case)
    _seed_sample_data()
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


def _get_smtp_sender() -> SMTPEmailSender | None:
    """SMTP設定が揃っていれば SMTPEmailSender を返す。未設定なら None。"""
    host = storage.get_setting("smtp_host") or os.getenv("SMTP_HOST")
    username = storage.get_setting("smtp_username") or os.getenv("SMTP_USERNAME")
    password = storage.get_setting("smtp_password") or os.getenv("SMTP_PASSWORD")
    if not (host and username and password):
        return None
    port = int(storage.get_setting("smtp_port") or os.getenv("SMTP_PORT", "587"))
    return SMTPEmailSender(host=host, port=port, username=username, password=password)


@app.post("/api/inquiries")
def submit_inquiry(data: InquiryInput):
    """問い合わせを受け付けてAI草案を生成する。自動モード時は自動承認・送信する。"""
    inquiry = make_inquiry(
        customer_name=data.customer_name,
        customer_email=data.customer_email,
        subject=data.subject,
        body=data.body,
    )
    categorized, draft = pipeline.run(inquiry)
    storage.save_inquiry(categorized)
    storage.save_draft(draft)

    flow_mode = storage.get_setting("flow_mode") or "review"
    auto_approved = False
    email_sent = False

    if flow_mode == "auto":
        threshold = float(storage.get_setting("auto_approve_confidence") or "0.95")
        if categorized.category_confidence >= threshold:
            storage.approve_draft(inquiry.id, draft.draft)
            auto_approved = True
            sender = _get_smtp_sender()
            if sender:
                try:
                    sender.send(
                        to_email=inquiry.customer_email,
                        to_name=inquiry.customer_name,
                        subject=inquiry.subject,
                        body=draft.draft,
                    )
                    email_sent = True
                except Exception:
                    pass

    return {
        "inquiry_id": inquiry.id,
        "category": categorized.category.value,
        "confidence": categorized.category_confidence,
        "auto_approved": auto_approved,
        "email_sent": email_sent,
    }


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
    """草案を承認してメールを送信する"""
    inquiry = storage.get_inquiry(inquiry_id)
    if not inquiry:
        raise HTTPException(status_code=404, detail="Not found")
    storage.approve_draft(inquiry_id, data.final_response)

    email_sent = False
    email_error = None
    smtp_host = storage.get_setting("smtp_host") or os.getenv("SMTP_HOST")
    smtp_username = storage.get_setting("smtp_username") or os.getenv("SMTP_USERNAME")
    smtp_password = storage.get_setting("smtp_password") or os.getenv("SMTP_PASSWORD")

    if smtp_host and smtp_username and smtp_password:
        try:
            sender = SMTPEmailSender(
                host=smtp_host,
                port=int(storage.get_setting("smtp_port") or os.getenv("SMTP_PORT", "587")),
                username=smtp_username,
                password=smtp_password,
            )
            sender.send(
                to_email=inquiry["customer_email"],
                to_name=inquiry["customer_name"],
                subject=inquiry["subject"],
                body=data.final_response,
            )
            email_sent = True
        except Exception as e:
            email_error = str(e)

    return {"status": "approved", "email_sent": email_sent, "email_error": email_error}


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
    """現在アクティブなプロンプトを返す。DBにバージョンがなければ現在のユースケースのデフォルトを返す"""
    from .prompts import USE_CASE_PROMPTS
    active = storage.get_active_prompt()
    if active:
        return active
    use_case = storage.get_setting("use_case") or load_config().use_case
    default_content = USE_CASE_PROMPTS.get(use_case, USE_CASE_PROMPTS["customer_support"])["system"]
    return {"content": default_content, "is_active": 1, "id": None}


class PromptEditInput(BaseModel):
    content: str


@app.post("/api/prompt/active")
def save_active_prompt(data: PromptEditInput):
    """プロンプトを手動編集して保存する"""
    if not data.content.strip():
        raise HTTPException(status_code=400, detail="プロンプトが空です")
    storage.save_prompt_version(data.content.strip(), improvement_reason="手動編集")
    return {"status": "saved"}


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


@app.get("/api/settings/usecase")
def get_usecase_settings():
    """現在のユースケース設定を返す"""
    config = load_config()
    return {
        "use_case": storage.get_setting("use_case") or config.use_case,
    }


@app.post("/api/settings/usecase")
def save_usecase_settings(data: dict):
    """ユースケースを切り替えてパイプラインを再初期化する"""
    global pipeline
    use_case = data.get("use_case", "")
    if use_case not in VALID_USE_CASES:
        raise HTTPException(status_code=400, detail=f"use_case は {VALID_USE_CASES} のいずれかを指定してください")
    storage.save_setting("use_case", use_case)
    # ユースケース変更時はプロンプトカスタマイズをリセット（新ユースケースのデフォルトを使う）
    storage.deactivate_all_prompts()
    pipeline = _init_pipeline(use_case)
    return {"status": "saved", "use_case": use_case}


class FlowSettingsInput(BaseModel):
    flow_mode: str  # "review" | "auto"
    auto_approve_confidence: float


@app.get("/api/settings/flow")
def get_flow_settings():
    """フロー設定を返す"""
    return {
        "flow_mode": storage.get_setting("flow_mode") or "review",
        "auto_approve_confidence": float(storage.get_setting("auto_approve_confidence") or "0.95"),
    }


@app.post("/api/settings/flow")
def save_flow_settings(data: FlowSettingsInput):
    """フロー設定を保存する"""
    if data.flow_mode not in ("review", "auto"):
        raise HTTPException(status_code=400, detail="flow_mode は 'review' または 'auto' を指定してください")
    if not (0.0 < data.auto_approve_confidence <= 1.0):
        raise HTTPException(status_code=400, detail="auto_approve_confidence は 0〜1 の範囲で指定してください")
    storage.save_setting("flow_mode", data.flow_mode)
    storage.save_setting("auto_approve_confidence", str(data.auto_approve_confidence))
    return {"status": "saved"}


class SmtpSettingsInput(BaseModel):
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_password: str = ""


@app.get("/api/settings/smtp")
def get_smtp_settings():
    """SMTP設定を返す。パスワードは保存済みかどうかのみ返す。"""
    return {
        "smtp_host": storage.get_setting("smtp_host") or os.getenv("SMTP_HOST", "smtp.gmail.com"),
        "smtp_port": int(storage.get_setting("smtp_port") or os.getenv("SMTP_PORT", "587")),
        "smtp_username": storage.get_setting("smtp_username") or os.getenv("SMTP_USERNAME", ""),
        "has_password": bool(storage.get_setting("smtp_password") or os.getenv("SMTP_PASSWORD", "")),
    }


@app.post("/api/settings/smtp")
def save_smtp_settings(data: SmtpSettingsInput):
    """SMTP設定を保存する"""
    storage.save_setting("smtp_host", data.smtp_host)
    storage.save_setting("smtp_port", str(data.smtp_port))
    storage.save_setting("smtp_username", data.smtp_username)
    if data.smtp_password:
        storage.save_setting("smtp_password", data.smtp_password)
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

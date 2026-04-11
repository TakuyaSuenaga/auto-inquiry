"""メールチャネルアダプター（IMAP受信 / SMTP送信）"""
import imaplib
import os
import smtplib
import uuid
from datetime import datetime
from email import message_from_bytes
from email.header import decode_header
from email.message import Message
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

from ..models import Inquiry
from .base import BaseChannelAdapter

load_dotenv()


def _decode_header_value(value: str) -> str:
    """RFC 2047 エンコードされたヘッダー値をデコードする"""
    parts = decode_header(value)
    decoded = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return "".join(decoded)


def _parse_address(raw: str) -> tuple[str, str]:
    """'名前 <email>' または 'email' 形式を (name, email) に分解する"""
    raw = _decode_header_value(raw).strip()
    if "<" in raw and ">" in raw:
        name = raw[: raw.index("<")].strip().strip('"')
        addr = raw[raw.index("<") + 1 : raw.index(">")].strip()
    else:
        name = raw.split("@")[0]
        addr = raw
    return name or addr.split("@")[0], addr


def _extract_body(msg: Message) -> str:
    """メールから本文を取り出す（text/plain 優先、なければ text/html からタグ除去）"""
    if msg.is_multipart():
        # text/plain を優先して探す
        for part in msg.walk():
            ct = part.get_content_type()
            if ct == "text/plain" and part.get("Content-Disposition") is None:
                charset = part.get_content_charset() or "utf-8"
                return part.get_payload(decode=True).decode(charset, errors="replace")
        # text/plain がなければ text/html からタグを除去
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                charset = part.get_content_charset() or "utf-8"
                html = part.get_payload(decode=True).decode(charset, errors="replace")
                return _strip_html(html)
    else:
        charset = msg.get_content_charset() or "utf-8"
        payload = msg.get_payload(decode=True)
        if payload:
            return payload.decode(charset, errors="replace")
    return ""


def _strip_html(html: str) -> str:
    """HTMLタグを除去してテキストだけ残す（簡易実装）"""
    import re
    text = re.sub(r"<[^>]+>", "", html)
    return re.sub(r"\s+", " ", text).strip()


def parse_email_message(raw: bytes) -> Inquiry:
    """生のメールバイト列を Inquiry に変換する"""
    msg = message_from_bytes(raw)
    subject = _decode_header_value(msg.get("Subject", "(件名なし)"))
    customer_name, customer_email = _parse_address(msg.get("From", "unknown"))
    body = _extract_body(msg).strip() or "(本文なし)"
    return Inquiry(
        id=str(uuid.uuid4()),
        customer_name=customer_name,
        customer_email=customer_email,
        subject=subject,
        body=body,
        received_at=datetime.now(),
    )


class SMTPEmailSender:
    """SMTP でメールを送信するクラス"""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
    ):
        self.host = host or os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.port = port or int(os.getenv("SMTP_PORT", "587"))
        self.username = username or os.getenv("SMTP_USERNAME", "")
        self.password = password or os.getenv("SMTP_PASSWORD", "")

    def send(self, to_email: str, to_name: str, subject: str, body: str) -> None:
        """メールを送信する。失敗時は例外を送出する。"""
        if not self.username or not self.password:
            raise ValueError("SMTP_USERNAME と SMTP_PASSWORD を設定してください。")

        msg = MIMEMultipart()
        msg["From"] = self.username
        msg["To"] = f"{to_name} <{to_email}>"
        msg["Subject"] = f"Re: {subject}"
        msg.attach(MIMEText(body, "plain", "utf-8"))

        with smtplib.SMTP(self.host, self.port) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login(self.username, self.password)
            smtp.sendmail(self.username, to_email, msg.as_string())


class IMAPEmailAdapter(BaseChannelAdapter):
    """IMAP サーバーから未読メールを取得して Inquiry に変換するアダプター"""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        username: str | None = None,
        password: str | None = None,
        mailbox: str = "INBOX",
    ):
        self.host = host or os.getenv("IMAP_HOST", "imap.gmail.com")
        self.port = port or int(os.getenv("IMAP_PORT", "993"))
        self.username = username or os.getenv("IMAP_USERNAME", "")
        self.password = password or os.getenv("IMAP_PASSWORD", "")
        self.mailbox = mailbox

    def fetch(self) -> list[Inquiry]:
        """未読メール（UNSEEN）を取得し、既読にしてから Inquiry リストを返す"""
        if not self.username or not self.password:
            raise ValueError("IMAP_USERNAME と IMAP_PASSWORD を .env に設定してください。")

        with imaplib.IMAP4_SSL(self.host, self.port) as imap:
            imap.login(self.username, self.password)
            imap.select(self.mailbox)

            _, data = imap.search(None, "UNSEEN")
            msg_ids = data[0].split()
            if not msg_ids:
                return []

            inquiries = []
            for msg_id in msg_ids:
                _, msg_data = imap.fetch(msg_id, "(RFC822)")
                raw = msg_data[0][1]
                try:
                    inquiry = parse_email_message(raw)
                    # 取得済みとして既読にする
                    imap.store(msg_id, "+FLAGS", "\\Seen")
                    inquiries.append(inquiry)
                except Exception:
                    # パース失敗した場合はスキップ（既読にはしない）
                    continue

            return inquiries

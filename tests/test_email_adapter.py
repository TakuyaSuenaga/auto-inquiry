"""IMAPEmailAdapter のメール解析ロジックのテスト"""
import email
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import pytest

from src.auto_inquiry.channels.email import (
    IMAPEmailAdapter,
    _decode_header_value,
    _parse_address,
    parse_email_message,
)


def _make_raw(
    subject: str,
    from_: str,
    body: str,
    charset: str = "utf-8",
    content_type: str = "text/plain",
) -> bytes:
    """テスト用のシンプルなメールバイト列を生成する"""
    msg = MIMEText(body, content_type.split("/")[1], charset)
    msg["Subject"] = subject
    msg["From"] = from_
    msg["To"] = "support@example.com"
    return msg.as_bytes()


def _make_multipart_raw(subject: str, from_: str, text: str, html: str) -> bytes:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))
    return msg.as_bytes()


class TestDecodeHeaderValue:
    def test_plain_ascii(self):
        assert _decode_header_value("Hello") == "Hello"

    def test_iso2022jp_encoded(self):
        # RFC 2047 エンコードされた日本語
        encoded = "=?iso-2022-jp?b?GyRCJUYlOSVIGyhC?="
        result = _decode_header_value(encoded)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_utf8_encoded(self):
        encoded = "=?utf-8?b?44OG44K544OI?="  # "テスト"
        result = _decode_header_value(encoded)
        assert "テスト" in result


class TestParseAddress:
    def test_name_and_email(self):
        name, addr = _parse_address("田中 太郎 <taro@example.com>")
        assert name == "田中 太郎"
        assert addr == "taro@example.com"

    def test_email_only(self):
        name, addr = _parse_address("taro@example.com")
        assert addr == "taro@example.com"
        assert name == "taro"

    def test_quoted_name(self):
        name, addr = _parse_address('"Taro Tanaka" <taro@example.com>')
        assert name == "Taro Tanaka"
        assert addr == "taro@example.com"


class TestParseEmailMessage:
    def test_basic_fields(self):
        raw = _make_raw(
            subject="返品したい",
            from_="田中 太郎 <taro@example.com>",
            body="先日購入した商品を返品したいです。",
        )
        inquiry = parse_email_message(raw)
        assert inquiry.subject == "返品したい"
        assert inquiry.customer_email == "taro@example.com"
        assert inquiry.customer_name == "田中 太郎"
        assert "返品" in inquiry.body

    def test_id_is_uuid_string(self):
        raw = _make_raw("件名", "test@example.com", "本文")
        inquiry = parse_email_message(raw)
        import uuid
        uuid.UUID(inquiry.id)  # 有効なUUIDであること

    def test_each_call_generates_unique_id(self):
        raw = _make_raw("件名", "test@example.com", "本文")
        i1 = parse_email_message(raw)
        i2 = parse_email_message(raw)
        assert i1.id != i2.id

    def test_multipart_prefers_plain_text(self):
        raw = _make_multipart_raw(
            subject="テスト",
            from_="a@b.com",
            text="プレーンテキスト本文",
            html="<p>HTML本文</p>",
        )
        inquiry = parse_email_message(raw)
        assert "プレーンテキスト本文" in inquiry.body
        assert "<p>" not in inquiry.body

    def test_empty_body_fallback(self):
        raw = _make_raw("件名", "a@b.com", "")
        inquiry = parse_email_message(raw)
        assert inquiry.body == "(本文なし)"

    def test_missing_subject_fallback(self):
        msg = MIMEText("本文", "plain", "utf-8")
        msg["From"] = "a@b.com"
        inquiry = parse_email_message(msg.as_bytes())
        assert inquiry.subject == "(件名なし)"


class TestIMAPEmailAdapterInit:
    def test_reads_from_env(self, monkeypatch):
        monkeypatch.setenv("IMAP_HOST", "imap.test.com")
        monkeypatch.setenv("IMAP_PORT", "993")
        monkeypatch.setenv("IMAP_USERNAME", "user@test.com")
        monkeypatch.setenv("IMAP_PASSWORD", "secret")
        adapter = IMAPEmailAdapter()
        assert adapter.host == "imap.test.com"
        assert adapter.port == 993
        assert adapter.username == "user@test.com"

    def test_explicit_params_override_env(self, monkeypatch):
        monkeypatch.setenv("IMAP_HOST", "imap.env.com")
        adapter = IMAPEmailAdapter(host="imap.explicit.com", port=143, username="u", password="p")
        assert adapter.host == "imap.explicit.com"
        assert adapter.port == 143

    def test_fetch_raises_without_credentials(self, monkeypatch):
        monkeypatch.delenv("IMAP_USERNAME", raising=False)
        monkeypatch.delenv("IMAP_PASSWORD", raising=False)
        adapter = IMAPEmailAdapter(host="imap.example.com", port=993, username="", password="")
        with pytest.raises(ValueError, match="IMAP_USERNAME"):
            adapter.fetch()

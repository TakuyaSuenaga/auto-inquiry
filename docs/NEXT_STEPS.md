# 次のステップ

直近で着手しやすいものを優先度順に記載。

---

## 1. 承認時のメール送信（難易度: 低・最優先）

承認ボタンを押したとき、`final_response` を顧客のメールアドレスに SMTP で送信する。

### 実装方針

```
承認ボタン
    ↓
POST /api/inquiries/{id}/approve
    ↓
storage.approve_draft()  ← 既存
    ↓
SMTPEmailSender.send()   ← 新規（channels/email.py に追加）
```

### 必要な変更

| ファイル | 変更内容 |
|---------|---------|
| `channels/email.py` | `SMTPEmailSender` クラスを追加 |
| `storage.py` | SMTP設定キー（`smtp_host` 等）を追加 |
| `server.py` | `approve()` で送信処理を呼び出す |
| `templates/index.html` | 設定タブにSMTP接続情報フォームを追加 |

### SMTP設定項目（設定タブに追加）

| 項目 | 例 |
|------|-----|
| SMTPホスト | `smtp.gmail.com` |
| ポート | `587`（STARTTLS）|
| 送信元アドレス | `support@example.com` |
| パスワード | Googleアプリパスワード |

---

## 2. 完全自動モード（難易度: 低）

`config.yaml` にフロー設定を追加し、確信度が閾値以上の場合は自動承認・送信する。

```yaml
flow:
  mode: review          # review（現在）| auto
  auto_approve_confidence: 0.95
```

### 実装方針

- `pipeline.run()` の結果に `category_confidence` が含まれている
- `server.py` の `submit_inquiry()` で confidence を見て自動承認分岐
- メール送信（タスク1）が完了していると自然につながる

---

## 3. エスカレーション通知（難易度: 中）

対応困難なカテゴリや信頼度の低い問い合わせを Slack に通知する。

```yaml
flow:
  escalation:
    enabled: true
    trigger: "category == 'other' or confidence < 0.6"
    notify: slack:#cs-escalation
```

---

## 4. Slack チャネル対応（難易度: 中）

Slack の特定チャンネルへの投稿を問い合わせとして受け取る。

```
src/auto_inquiry/channels/
└── slack.py    # Slack Bolt で Webhook 受信 → Inquiry に変換
```

---

## 既知の課題

- ChromaDB の差分更新未対応（再インデックス時は全件再構築）
- UIのエラーハンドリングが最小限（APIエラー時のメッセージが簡素）
- 承認済みQ&AのRAG追記が重複チェックなし（同じケースが複数回追記される可能性）

# 次のステップ

直近で着手しやすいものを優先度順に記載。

---

## 1. エスカレーション通知（難易度: 中）

対応困難なカテゴリや信頼度の低い問い合わせを Slack に通知する。

```yaml
flow:
  escalation:
    enabled: true
    trigger: "category == 'other' or confidence < 0.6"
    notify: slack:#cs-escalation
```

---

## 2. Slack チャネル対応（難易度: 中）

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
- `prompt_versions` テーブルにユースケース列がない（ユースケースをまたいだバージョン管理が未整理）

# 設計ロードマップ

将来的に「導入先に合わせて構成を選べるシステム」を目指します。
このドキュメントは実装の方向性と設計上の判断を記録するためのものです。

---

## ゴールイメージ

導入する会社・部署ごとに、以下の軸で構成を選んで組み合わせられるシステム。

```
┌──────────────────────────────────────────┐
│  チャネル選択                             │
│   ☐ メール  ☐ チャット  ☐ Webフォーム   │
├──────────────────────────────────────────┤
│  ユースケース選択                         │
│   ☐ カスタマーサポート                   │
│   ☐ 社内ヘルプデスク                     │
│   ☐ FAQ自動応答                          │
├──────────────────────────────────────────┤
│  対応フロー選択                           │
│   ☐ AI草案 → 人間レビュー → 送信        │
│   ☐ AI完全自動返信                       │
│   ☐ エスカレーション設定あり             │
├──────────────────────────────────────────┤
│  自己改善選択                             │
│   ☐ RAG知識ベース更新                    │
│   ☐ プロンプト自動改善                   │
│   ☐ ファインチューニング                  │
└──────────────────────────────────────────┘
```

---

## フェーズ計画

### 実装済み（フェーズ1〜7 + フェーズ8一部）

- [x] コアパイプライン（分類 → RAG → 草案生成）
- [x] ChromaDB による RAG
- [x] スタッフレビューUI（FastAPI + HTML）
- [x] プロンプト自動改善（編集履歴の分析）
- [x] ユースケース別プリセット（customer_support / helpdesk、設定UIから切り替え）
- [x] IMAP メール受信（`channels/email.py`、手動トリガー）
- [x] SMTP メール送信（承認時に顧客へ自動返信、`channels/email.py`）
- [x] 設定UI（IMAP・SMTP・フロー・ユースケースをブラウザから設定・DB保存）
- [x] Docker 対応（`Dockerfile` / `docker-compose.yml`）
- [x] RAG知識ベース自動更新（承認済みQ&Aを `resolved_cases.md` に追記）
- [x] プロンプト改善の効果測定（バージョンごとの編集率推移）
- [x] プロンプト手動編集（自己改善タブから現在のプロンプトを直接編集・保存）
- [x] 完全自動モード（確信度が閾値以上の問い合わせを自動承認・送信）
- [x] ページタイトルのタブ連動
- [x] 初回起動時のサンプルデータ自動投入（DBが空のとき `sample_inquiries.json` を流し込む）

---

### フェーズ5: チャネル対応

**目的:** メール・チャット・フォームからの受信を統一パイプラインに流す

#### 設計方針

チャネルごとに「受信アダプター」を実装し、共通の `Inquiry` モデルに変換してパイプラインに渡す。

```
メール受信         → EmailAdapter    ┐
チャットWebhook    → ChatAdapter     ├→ Inquiry モデル → pipeline.run()
Webフォームsubmit  → FormAdapter     ┘
```

#### 実装候補

| チャネル | 方法 | 備考 |
|---------|------|------|
| **メール** | IMAP ポーリング or SendGrid Inbound Parse Webhook | 定期バッチ or リアルタイム |
| **チャット** | Slack Bot (Bolt) / LINE Messaging API | Webhook で受信 |
| **Webフォーム** | 現行の `/api/inquiries` POST をそのまま活用 | 既に実装済み |

#### ファイル構成イメージ

```
src/auto_inquiry/channels/
├── __init__.py
├── base.py        # BaseChannelAdapter（抽象クラス）
├── email.py       # IMAP or Webhook 受信
├── slack.py       # Slack Bolt
└── form.py        # 現行のフォーム（既存コードを移動）
```

#### 設定ファイルイメージ

```yaml
# config.yaml
channels:
  - type: email
    imap_host: imap.example.com
    polling_interval: 60  # 秒
  - type: slack
    bot_token: xoxb-...
    target_channel: C012AB3CD
```

---

### フェーズ6: ユースケース別プリセット

**目的:** カスタマーサポート / 社内ヘルプデスク / FAQ で初期設定を切り替えやすくする

#### 設計方針

ユースケースごとにプロンプトテンプレートと知識ベースのディレクトリを差し替えられるようにする。

```
config.yaml に use_case: customer_support を指定
    ↓
プロンプト:  prompts/customer_support/system.md を読み込む
知識ベース: data/knowledge/customer_support/ を参照
```

#### ユースケース差分

| 項目 | カスタマーサポート | 社内ヘルプデスク | FAQ自動応答 |
|-----|------------------|----------------|------------|
| カテゴリ | 返品/配送/支払い | IT/人事/総務 | なし（直接回答） |
| 知識ベース | 規約・FAQ | 社内マニュアル | Q&Aドキュメント |
| レビュー | 任意 | 任意 | 基本なし（自動） |
| トーン | 丁寧・共感 | 簡潔・実務的 | 簡潔 |

---

### フェーズ7: 対応フロー設定

**目的:** レビューあり/完全自動/エスカレーションをフロー設定で切り替え

#### 設計方針

```python
# config.yaml
flow:
  mode: review          # review | auto | escalate_first
  auto_approve_confidence: 0.95  # この確信度以上は自動送信
  escalation:
    enabled: true
    trigger: category == "other" or confidence < 0.6
    notify: slack:#cs-escalation
```

#### フローバリエーション

```
[review モード]
  生成 → レビューUI → スタッフ承認 → 送信

[auto モード]
  生成 → 自動送信（確信度が閾値以上の場合）
       → 閾値未満はレビューに回す

[escalate_first モード]
  分類 → 対応困難カテゴリは即エスカレーション
       → その他はreview or auto
```

---

### フェーズ8: 自己改善の拡張

#### A: RAG知識ベースの自動更新（優先度: 高）

承認済み Q&A ペアを自動でナレッジに追加する。

```
スタッフが承認した回答
    ↓
Q: 問い合わせ本文  A: 最終回答 としてknowledge/に追記
    ↓
次回起動時にChromaDBへ自動インデックス
```

実装: `storage.get_approved_with_edits()` → `knowledge/resolved_cases.md` に追記 → `kb.build(force=True)`

#### B: プロンプト自動改善（実装済み）

- [x] 編集履歴の分析（`improver.py`）
- [x] バージョン管理（`prompt_versions` テーブル）
- [ ] 改善の効果測定（改善前後の編集率を比較）
- [ ] 改善サイクルの自動化（N件承認されたら自動実行）

#### C: ファインチューニング（優先度: 低）

Anthropic の Fine-tuning API が公開された段階で対応。

```
前提条件:
- 正解データが数百件以上必要
- JSONL形式（prompt / completion ペア）でエクスポート
- コストが高いため費用対効果の検討が必要

準備として今できること:
- 承認済みデータを fine_tune_export.jsonl に定期エクスポートする機能を追加
- データを蓄積しておく
```

---

## 設定ファイル構成イメージ（将来形）

```yaml
# config.yaml（導入先ごとに用意）

shop_name: "サンプルショップ"
use_case: customer_support   # customer_support | helpdesk | faq

channels:
  - type: form               # 現行UIのフォーム
  # - type: email
  # - type: slack

flow:
  mode: review               # review | auto
  # auto_approve_confidence: 0.95

improvement:
  rag_auto_update: false     # 承認済みをRAGに自動追加
  prompt_auto_improve: true  # N件で自動改善
  prompt_improve_threshold: 10
```

---

## 優先順位まとめ

| フェーズ | 内容 | 優先度 | 難易度 | 状態 |
|---------|------|--------|--------|------|
| 5 | メール受信（IMAP）| 高 | 中 | ✅ 完了 |
| 5 | メール送信（SMTP）| 高 | 低 | ✅ 完了 |
| 5 | Slack対応 | 中 | 中 | 未着手 |
| 6 | ユースケース別プリセット | 高 | 低 | ✅ 完了 |
| 7 | 完全自動モード | 中 | 低 | ✅ 完了 |
| 7 | エスカレーション | 中 | 中 | 未着手 |
| 8-A | RAG自動更新 | 高 | 低 | ✅ 完了 |
| 8-B | プロンプト改善の効果測定 | 中 | 低 | ✅ 完了 |
| 8-C | ファインチューニング | 低 | 高 | 未着手 |

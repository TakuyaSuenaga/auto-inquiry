# auto-inquiry

AIによる問い合わせ自動対応と自己改善のシステムです。

## 目的

カスタマーサポート業務における問い合わせ対応を AI で補助します。
スタッフが草案をレビュー・編集して承認する運用を通じて、AIの回答品質を継続的に改善します。

## 概要

```
顧客の問い合わせ
    ↓
カテゴリ自動分類（返品 / 配送 / 支払い など）
    ↓
社内ポリシー・FAQ を参照（RAG）
    ↓
Claude が回答草案を生成
    ↓
スタッフがブラウザ上でレビュー・編集・承認
    ↓
編集データの蓄積 → プロンプト自動改善
```

## 実装

| モジュール | 役割 |
|-----------|------|
| `pipeline.py` | 分類 → RAG検索 → 草案生成のパイプライン |
| `rag.py` | ChromaDB を使った知識ベース検索 |
| `prompts.py` | ユースケース別プロンプト定義 |
| `storage.py` | SQLite による問い合わせ・草案・プロンプト履歴・設定の永続化 |
| `improver.py` | 編集履歴の分析とプロンプト自動改善 |
| `knowledge_updater.py` | 承認済みQ&Aの知識ベース自動追記 |
| `config.py` | `config.yaml` のローダー |
| `channels/email.py` | IMAP メール受信アダプター |
| `server.py` | FastAPI サーバー・レビューUI |

**技術スタック:** Python / FastAPI / Claude API (Anthropic) / ChromaDB / SQLite / PyYAML

## 使い方

### Docker で起動する（推奨）

```bash
# APIキーを設定
cp env.example .env
# .env を編集して ANTHROPIC_API_KEY を設定

# 起動（初回はイメージのビルドと埋め込みモデルのDL〔約80MB〕が走ります）
docker compose up --build
```

ブラウザで `http://localhost:8000` を開きます。

### ローカルで起動する

```bash
uv sync
cp env.example .env  # ANTHROPIC_API_KEY を設定
uv run uvicorn src.auto_inquiry.server:app --reload --port 8000
```

### レビュータブ

問い合わせを入力すると、AIが自動でカテゴリを分類し、回答草案を生成します。
スタッフは草案を確認・編集し、承認または却下します。

![レビュータブ](docs/assets/images/review.png)

### 自己改善タブ

承認時に編集されたケースが3件以上たまると「改善を実行」が使えます。
Claude が編集パターンを分析し、改善されたプロンプトを自動生成・適用します。
バージョン履歴で過去のプロンプトと、バージョンごとの編集率（効果測定）を確認できます。

![自己改善タブ](docs/assets/images/improve.png)

### 設定タブ

メール受信（IMAP）の接続情報を設定します。

![設定タブ](docs/assets/images/settings.png)

### Gmail からメールを取得する

1. **設定タブ**を開き、IMAP接続情報を入力して保存する

   | 項目 | 値 |
   |------|-----|
   | IMAPホスト | `imap.gmail.com` |
   | ポート | `993` |
   | メールアドレス | Gmailアドレス |
   | パスワード | Googleアカウントのアプリパスワード（16桁）|

   > **アプリパスワードの発行:** Googleアカウント → セキュリティ → 2段階認証を有効化 → [アプリパスワード](https://myaccount.google.com/apppasswords) で発行

2. **レビュータブ**の「メール取得」ボタンをクリック → 未読メールが自動で問い合わせとして処理される

### ユースケースの切り替え

`config.yaml` の `use_case` を変更するとプロンプトと知識ベースが切り替わります。

```yaml
use_case: customer_support  # customer_support | helpdesk
```

| 値 | 対象 | カテゴリ |
|----|------|---------|
| `customer_support` | ECサイトCS | 返品 / 配送 / 支払い / 商品 / アカウント |
| `helpdesk` | 社内ヘルプデスク | IT・システム / 人事・労務 / 総務・施設 |

変更後はサーバーを再起動してください（Docker の場合は `docker compose restart`）。

### 知識ベースの更新

`data/knowledge/<use_case>/` 以下の Markdown ファイルを編集するとRAGの参照情報を更新できます。
サーバー再起動時に自動で再インデックスされます。

```
data/knowledge/
├── customer_support/
│   ├── faq.md
│   ├── return_policy.md
│   ├── shipping_policy.md
│   └── payment_policy.md
└── helpdesk/
    ├── it_support.md
    └── hr_policy.md
```

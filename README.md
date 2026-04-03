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
| `prompts.py` | システムプロンプト・分類プロンプト定義 |
| `storage.py` | SQLite による問い合わせ・草案・プロンプト履歴の永続化 |
| `improver.py` | 編集履歴の分析とプロンプト自動改善 |
| `server.py` | FastAPI サーバー・レビューUI |

**技術スタック:** Python / FastAPI / Claude API (Anthropic) / ChromaDB / SQLite

## 使い方

### 1. セットアップ

```bash
# 依存パッケージのインストール
uv sync

# APIキーの設定
cp env.example .env
# .env を編集して ANTHROPIC_API_KEY を設定
```

### 2. サーバー起動

```bash
uv run uvicorn src.auto_inquiry.server:app --reload --port 8000
```

ブラウザで `http://localhost:8000` を開きます。

### 3. レビュータブ

問い合わせを入力すると、AIが自動でカテゴリを分類し、回答草案を生成します。
スタッフは草案を確認・編集し、承認または却下します。

![レビュータブ](docs/assets/images/review.png)

### 4. 自己改善タブ

承認時に編集されたケースが3件以上たまると「改善を実行」が使えます。
Claude が編集パターンを分析し、改善されたプロンプトを自動生成・適用します。
バージョン履歴で過去のプロンプトを確認できます。

![自己改善タブ](docs/assets/images/improve.png)

### 知識ベースの更新

`data/knowledge/` 以下の Markdown ファイルを編集するとRAGの参照情報を更新できます。
サーバー再起動時に自動で再インデックスされます。

```
data/knowledge/
├── faq.md              # よくある質問
├── return_policy.md    # 返品・交換ポリシー
├── shipping_policy.md  # 配送ポリシー
└── payment_policy.md   # 支払い・請求ポリシー
```

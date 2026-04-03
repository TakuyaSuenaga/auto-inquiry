# auto-inquiry プロジェクト概要

AIによる問い合わせ自動対応と自己改善のシステム。
現在はECサイトCSをサンプルケースとして実装済み。
将来的には導入先に合わせてチャネル・ユースケース・フロー・改善方式を選んで構築できるシステムを目指す。

## ディレクトリ構成

```
src/auto_inquiry/
├── models.py      # Inquiry / InquiryWithCategory / DraftResponse（Pydantic）
├── prompts.py     # デフォルトのシステムプロンプト・分類プロンプト・回答プロンプト
├── rag.py         # ChromaDB を使った知識ベース構築・検索（KnowledgeBaseクラス）
├── pipeline.py    # 分類 → RAG → 草案生成のメインパイプライン（InquiryPipelineクラス）
├── storage.py     # SQLite永続化（問い合わせ・草案・プロンプトバージョン履歴）
├── improver.py    # 編集履歴の分析とプロンプト自動改善（analyze_and_improve関数）
└── server.py      # FastAPI サーバー（レビューUI + REST API）

data/
├── knowledge/     # RAGの参照ドキュメント（.mdファイルを追加するだけで反映）
│   ├── faq.md
│   ├── return_policy.md
│   ├── shipping_policy.md
│   └── payment_policy.md
├── chroma_db/     # ChromaDBのインデックス（.gitignore済み）
├── inquiries.db   # SQLite DB（.gitignore済み）
└── sample_inquiries.json

templates/
└── index.html     # レビューUI（バニラHTML+JS、外部依存なし）

docs/
└── ROADMAP.md     # 将来実装の設計方針（フェーズ5〜8）
```

## 処理フロー

```
POST /api/inquiries
    → pipeline.classify()       # Haiku でカテゴリ分類（JSON返却）
    → pipeline.generate_draft() # RAG検索 → Haiku で回答草案生成
    → storage.save_inquiry() / save_draft()

POST /api/inquiries/{id}/approve
    → storage.approve_draft()   # final_response を保存（編集があれば draft と異なる）

POST /api/improve
    → improver.analyze_and_improve()
        → storage.get_approved_with_edits()  # 編集ありの承認ケースを取得（最低3件必要）
        → Sonnet で問題点分析・新プロンプト生成
        → storage.save_prompt_version()      # DB に保存してアクティブ化
    → 次回の generate_draft() からアクティブプロンプトが使われる
```

## 主要な設計上のポイント

- **モデル使い方**: 分類・草案生成は `claude-haiku-4-5-20251001`（コスト効率）、プロンプト改善分析は `claude-sonnet-4-6`
- **RAG**: `DefaultEmbeddingFunction`（all-MiniLM-L6-v2）を使用。初回起動時にモデルをダウンロード（約80MB、キャッシュされる）
- **プロンプト管理**: デフォルトは `prompts.py`、改善後は `prompt_versions` テーブルのアクティブ版を使用。`improver.get_current_system_prompt()` で取得
- **知識ベース更新**: `data/knowledge/` の `.md` を編集後、サーバー再起動で自動再インデックス（`kb.build()` は既存データがあればスキップ、`force=True` で再構築）

## 起動方法

```bash
uv run uvicorn src.auto_inquiry.server:app --reload --port 8000
```

`.env` に `ANTHROPIC_API_KEY` が必要。`env.example` を参照。

## 今後の実装（docs/ROADMAP.md 参照）

- フェーズ5: メール・Slack チャネル対応（アダプターパターン）
- フェーズ6: ユースケース別プリセット（CS / ヘルプデスク / FAQ）
- フェーズ7: 完全自動モード・エスカレーション設定
- フェーズ8: RAG自動更新・プロンプト改善の効果測定・ファインチューニング準備

# 次のステップ

直近で着手しやすいものを優先度順に記載。

## すぐできる（難易度: 低）

### 1. RAG知識ベースの自動更新
承認済みQ&Aを `data/knowledge/resolved_cases.md` に自動追記する。

```python
# storage.get_approved_with_edits() の結果を
# data/knowledge/resolved_cases.md に追記
# → kb.build(force=True) で再インデックス
```

関連ファイル: `storage.py`, `rag.py`, `server.py`（エンドポイント追加）

### 2. ユースケース別プリセット
`config.yaml` で `use_case: helpdesk` を指定すると、プロンプトと知識ベースが切り替わるようにする。

関連ファイル: `prompts.py`（プリセット追加）, `pipeline.py`（設定読み込み）

---

## 少し時間がかかるもの（難易度: 中）

### 3. メールチャネル対応
IMAP ポーリングで受信 → `Inquiry` モデルに変換 → パイプラインに流す。

新規ファイル: `src/auto_inquiry/channels/email.py`

### 4. 完全自動モード
確信度が閾値以上の場合はレビューなしで自動送信。

関連ファイル: `pipeline.py`, `server.py`, `config.yaml`（モード設定）

---

## 現在の既知の課題

- ChromaDB の再インデックスが `force=True` のときのみで、知識ベースの差分更新は未対応
- プロンプト改善の効果測定（改善前後の編集率比較）が未実装
- UIのエラーハンドリングが最小限（API失敗時の表示なし）

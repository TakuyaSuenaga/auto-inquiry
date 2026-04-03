"""RAGモジュール: 知識ベースの構築・検索"""
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction


KNOWLEDGE_DIR = Path(__file__).parent.parent.parent / "data" / "knowledge"
CHROMA_DIR = Path(__file__).parent.parent.parent / "data" / "chroma_db"
COLLECTION_NAME = "knowledge_base"


def _split_into_chunks(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """テキストをオーバーラップ付きでチャンク分割する"""
    lines = text.splitlines()
    chunks = []
    current = []
    current_len = 0

    for line in lines:
        line_len = len(line)
        if current_len + line_len > chunk_size and current:
            chunks.append("\n".join(current))
            # オーバーラップ: 末尾N行を次のチャンクに引き継ぐ
            overlap_lines = []
            overlap_count = 0
            for l in reversed(current):
                if overlap_count + len(l) > overlap:
                    break
                overlap_lines.insert(0, l)
                overlap_count += len(l)
            current = overlap_lines
            current_len = overlap_count

        current.append(line)
        current_len += line_len

    if current:
        chunks.append("\n".join(current))

    return [c.strip() for c in chunks if c.strip()]


class KnowledgeBase:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.ef = DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=self.ef,
            metadata={"hnsw:space": "cosine"},
        )

    def build(self, force: bool = False) -> int:
        """知識ベースをChromaDBに登録する。force=Trueで再構築。"""
        if force:
            self.client.delete_collection(COLLECTION_NAME)
            self.collection = self.client.get_or_create_collection(
                name=COLLECTION_NAME,
                embedding_function=self.ef,
                metadata={"hnsw:space": "cosine"},
            )

        if self.collection.count() > 0 and not force:
            return self.collection.count()

        docs, ids, metadatas = [], [], []
        for md_file in sorted(KNOWLEDGE_DIR.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            chunks = _split_into_chunks(text)
            for i, chunk in enumerate(chunks):
                docs.append(chunk)
                ids.append(f"{md_file.stem}_{i}")
                metadatas.append({"source": md_file.name, "chunk_index": i})

        if docs:
            self.collection.add(documents=docs, ids=ids, metadatas=metadatas)

        return len(docs)

    def retrieve(self, query: str, k: int = 3) -> list[dict]:
        """クエリに関連する上位k件のチャンクを返す"""
        results = self.collection.query(
            query_texts=[query],
            n_results=min(k, self.collection.count()),
        )
        chunks = []
        for doc, meta, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            chunks.append({
                "text": doc,
                "source": meta["source"],
                "score": 1 - distance,  # cosine distance → similarity
            })
        return chunks

    def format_context(self, chunks: list[dict]) -> str:
        """検索結果を読みやすいテキストに変換する"""
        parts = []
        for chunk in chunks:
            parts.append(f"[出典: {chunk['source']}]\n{chunk['text']}")
        return "\n\n---\n\n".join(parts)

from datetime import datetime
from pathlib import Path
import json

import faiss
import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer


BOT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BOT_DIR.parent

KNOWLEDGE_BASE_DIR = PROJECT_ROOT / "data" / "knowledge_base_final"

CHUNK_SIZE = 800
CHUNK_OVERLAP = 150

INDEX_DIR = BOT_DIR / "index"
INDEX_PATH = INDEX_DIR / "faiss.index"
META_PATH = INDEX_DIR / "metadata.json"

MODEL_NAME = "BAAI/bge-base-en"
EMBEDDING_DIM = 768


text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def load_documents():
    if not KNOWLEDGE_BASE_DIR.exists():
        raise FileNotFoundError(
            f"Knowledge base directory does not exist: {KNOWLEDGE_BASE_DIR}"
        )

    for file_path in KNOWLEDGE_BASE_DIR.rglob("*"):
        if file_path.suffix.lower() not in {".md", ".txt"}:
            continue

        text = file_path.read_text(encoding="utf-8")
        yield file_path, text


def chunk_document(file_path: Path, text: str):
    chunks = text_splitter.split_text(text)

    result = []
    for idx, chunk in enumerate(chunks):
        result.append(
            {
                "id": f"{file_path.stem}_{idx}",
                "text": chunk,
                "metadata": {
                    "source": str(file_path),
                    "chunk_index": idx,
                    "total_chunks": len(chunks),
                },
            }
        )
    return result


def main():
    total_chunks = []

    for file_path, text in load_documents():
        chunks = chunk_document(file_path, text)
        total_chunks.extend(chunks)

    if not total_chunks:
        raise RuntimeError(
            f"No chunks were generated from {KNOWLEDGE_BASE_DIR}. "
            "Check the data path and input files."
        )

    INDEX_DIR.mkdir(parents=True, exist_ok=True)

    texts = [f"passage: {c['text']}" for c in total_chunks]

    model = SentenceTransformer(MODEL_NAME)

    print(f"Knowledge base: {KNOWLEDGE_BASE_DIR}")
    print(f"Total chunks: {len(total_chunks)}")

    print("Start embeddings generation")
    start_gen = datetime.now()
    embeddings = model.encode(
        texts, show_progress_bar=True, convert_to_numpy=True, normalize_embeddings=True
    )
    embeddings = np.asarray(embeddings, dtype="float32")
    finish_gen = datetime.now()
    print("Finish embeddings generation")

    if embeddings.ndim != 2 or embeddings.shape[0] == 0:
        raise RuntimeError(
            f"Embeddings have invalid shape {embeddings.shape}. "
            "Expected a 2D non-empty array."
        )

    print(f"Generation time: {(finish_gen - start_gen).seconds}")

    index = faiss.IndexFlatIP(EMBEDDING_DIM)
    index.add(embeddings)

    faiss.write_index(index, str(INDEX_PATH))

    metadata = [
        {
            "id": c["id"],
            "source": c["metadata"]["source"],
            "chunk_index": c["metadata"]["chunk_index"],
            "total_chunks": c["metadata"]["total_chunks"],
            "text": c["text"],
        }
        for c in total_chunks
    ]

    with META_PATH.open("w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    print(f"Index saved to: {INDEX_PATH}")
    print(f"Metadata saved to: {META_PATH}")


if __name__ == "__main__":
    main()

import json
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from bot.build_index import INDEX_PATH, META_PATH, MODEL_NAME

TOP_K = 5


def main():
    query = input("Введите запрос: ")

    model = SentenceTransformer(MODEL_NAME)
    query_embedding = model.encode(f"query: {query}", normalize_embeddings=True)

    index = faiss.read_index(str(INDEX_PATH))

    with open(META_PATH, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    scores, indices = index.search(np.array([query_embedding]), TOP_K)

    print("\nРезультаты поиска:\n")

    for score, idx in zip(scores[0], indices[0]):
        chunk = metadata[idx]
        print(f"Score: {score:.4f}")
        print(f"Source: {chunk['source']}")
        print(f"Text: {chunk['text'][:300]}...")
        print("-" * 80)


if __name__ == "__main__":
    main()

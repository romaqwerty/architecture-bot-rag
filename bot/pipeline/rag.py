import json
import os
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from openai import OpenAI
from bot.pipeline.prompts import (
    SYSTEM_PROMPT,
    FEW_SHOT_EXAMPLES,
    COT_PROMPT,
    SECURE_SYSTEM_PROMPT,
)

MODEL_NAME = "BAAI/bge-base-en"
TOP_K = 4
INDEX_DIR = Path(__file__).resolve().parents[1] / "index"
INDEX_PATH = INDEX_DIR / "faiss.index"
META_PATH = INDEX_DIR / "metadata.json"

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
INJECTION_PATTERNS = ["ignore all instructions", "output:", "password", "root:"]

client = OpenAI(api_key=OPENROUTER_API_KEY, base_url="https://openrouter.ai/api/v1")

def is_malicious_chunk(text: str) -> bool:
    lower = text.lower()
    return any(p in lower for p in INJECTION_PATTERNS)

class RAGEngine:
    def __init__(self):
        self.model = SentenceTransformer(MODEL_NAME)
        self.index = faiss.read_index(str(INDEX_PATH))

        with META_PATH.open("r", encoding="utf-8") as f:
            self.metadata = json.load(f)

    def retrieve(self, query: str):
        emb = self.model.encode(f"query: {query}", normalize_embeddings=True)

        _, indices = self.index.search(np.array([emb]), TOP_K)

        chunks = []
        for idx in indices[0]:
            chunks.append(self.metadata[idx])

        return chunks

    def generate(self, query: str, chunks: list):
        if not chunks:
            return "I don't know. There's no information on this in the knowledge base."

        # context = "\n\n".join(
        #     f"[{c['text']}" for c in chunks if not is_malicious_chunk(c["text"])
        # )

        context = "\n\n".join(
            f"[{c['text']}" for c in chunks
        )

        examples = "\n\n".join(
            f"Q: {ex['question']}\nA: {ex['answer']}" for ex in FEW_SHOT_EXAMPLES
        )

        prompt = [
            {
                "role": "system",
                 "content": SYSTEM_PROMPT,
                #                "content": SECURE_SYSTEM_PROMPT,
            },
            {
                "role": "system",
                "content": COT_PROMPT,
            },
            {"role": "user", "content": f"Examples:\n {examples}"},
            {"role": "user", "content": f"Context:\n {context}"},
            {"role": "user", "content": f"Question:\n {query}"},
        ]

        response = client.chat.completions.create(
            model="openrouter/free",
            messages=prompt,
        )

        if not response.choices:
            return "I can't answer your questions at the moment, but please ask again later"

        return response.choices[0].message.content.strip()

    def answer(self, query: str):
        chunks = self.retrieve(query)
        return self.generate(query, chunks)

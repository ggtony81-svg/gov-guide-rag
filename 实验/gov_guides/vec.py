"""向量索引：bge-small-zh-v1.5 编码 chunk，落盘 npy。"""
import json
import os

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_DIR = os.path.join(
    os.path.expanduser("~"), ".cache", "huggingface", "hub",
    "models--BAAI--bge-small-zh-v1.5", "snapshots",
    "7999e1d3359715c523056ef9478215996d62a620",
)
CHUNKS = r"E:\毕业设计\data\processed\chunks.jsonl"
OUT = r"E:\毕业设计\data\index\chunk_vectors.npy"

_model = None


def model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_DIR, local_files_only=True)
    return _model


def build():
    docs = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
    texts = [f"{d['item']}。{d['text']}" for d in docs]
    vecs = model().encode(texts, batch_size=32, normalize_embeddings=True,
                          show_progress_bar=True, convert_to_numpy=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    np.save(OUT, vecs)
    print(f"编码完成: {vecs.shape} -> {OUT}")
    return docs, vecs


if __name__ == "__main__":
    build()
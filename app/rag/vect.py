"""向量召回：bge-small-zh-v1.5 把问题编码成向量，和 chunk 向量算余弦相似度。

索引是本地 npy（任务书原文「向量索引本地持久化」），不引向量数据库。
"""
import numpy as np
from sentence_transformers import SentenceTransformer

from app.core import config

_MODEL = None


def model():
    global _MODEL
    if _MODEL is None:
        # 只读本地缓存，避免答辩现场断网时去拉模型
        _MODEL = SentenceTransformer("BAAI/bge-small-zh-v1.5", local_files_only=True)
    return _MODEL


def encode_queries(texts, normalize=True):
    return model().encode(list(texts), normalize_embeddings=normalize,
                          convert_to_numpy=True, show_progress_bar=False)


def load_vectors():
    if not config.VECTORS.exists():
        raise FileNotFoundError(
            "缺少向量索引 %s，先跑 `python -m app.services.indexing` 重建" % config.VECTORS)
    return np.load(config.VECTORS)


def build(chunks, batch_size=32):
    """重建索引：chunk 文本前面拼上事项名，让向量也吃到事项名信息。"""
    texts = ["%s。%s" % (c["item"], c["text"]) for c in chunks]
    vecs = model().encode(texts, batch_size=batch_size, normalize_embeddings=True,
                          show_progress_bar=True, convert_to_numpy=True)
    config.VECTORS.parent.mkdir(parents=True, exist_ok=True)
    np.save(config.VECTORS, vecs)
    return vecs
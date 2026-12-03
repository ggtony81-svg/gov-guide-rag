"""重建检索索引：从 MySQL 读知识块，重算向量并落盘。

管理员的「重建检索索引」按钮和命令行用的是同一个函数。
"""
import json

import numpy as np

from app.core import config, db
from app.rag import vect


def rebuild():
    """返回 {chunks, vectors, dim, elapsed_ms}。"""
    import time
    t0 = time.time()
    chunks = db.query("SELECT id, item_name AS item, kind, text FROM chunk ORDER BY id")
    if not chunks:
        raise RuntimeError("chunk 表是空的，先导入指南")
    vecs = vect.build(chunks)
    # BM25 是内存索引，进程内重建靠 retriever.reload()
    from app.rag import retriever
    retriever.reload()
    return {"chunks": len(chunks), "vectors": int(vecs.shape[0]), "dim": int(vecs.shape[1]),
            "elapsed_ms": int((time.time() - t0) * 1000)}


def export_snapshot(path=None):
    """把当前库里的块导出成 jsonl，方便写论文时核对数据。"""
    path = path or (config.DATA / "processed" / "chunks_snapshot.jsonl")
    rows = db.query("SELECT item_name AS item, kind, text, url, dept FROM chunk ORDER BY id")
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return str(path), len(rows)


if __name__ == "__main__":
    print(rebuild())
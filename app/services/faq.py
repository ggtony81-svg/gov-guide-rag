"""常见问题沉淀：导办员答过的内容写回知识库，下次检索能召回。

注意向量索引是按 chunk 表 id 顺序存的，所以新增块必须同时追加一条向量，
再重建 BM25——否则「向量条数与知识块条数对不上」，检索会直接报错。
"""
import numpy as np

from app.core import config, db
from app.rag import retriever, vect


def add(query, answer, operator="导办员"):
    text = "【常见问题】问：%s\n答：%s" % (query.strip(), answer.strip())
    chunk_id = db.execute(
        "INSERT INTO chunk (item_name, kind, text, url, dept, seq) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        ("常见问题", "常见问题", text, "", operator, 0))

    vec = vect.encode_queries(["常见问题。" + text])[0]
    arr = np.load(config.VECTORS)
    np.save(config.VECTORS, np.vstack([arr, vec]))
    retriever.reload()
    return chunk_id
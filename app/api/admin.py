"""管理员接口：事项/别名/公告维护、索引重建、导入、检索调试、日志与指标。

「检索调试」是答辩讲流程的那一页：能同时看到别名扩展、BM25 与向量各自的名次和分数、
重排前后的顺序变化。
"""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.deps import require
from app.core import config, db
from app.rag import retriever as R
from app.services import indexing, ingest

router = APIRouter(prefix="/api/admin", tags=["管理员"])
ADMIN = Depends(require("管理员"))


class ItemBody(BaseModel):
    dept: str | None = None
    type: str | None = None
    url: str | None = None


class AliasBody(BaseModel):
    term: str
    expansions: list[str]


class NoticeBody(BaseModel):
    title: str
    body: str
    category: str = "通知"
    item_name: str = ""


# ---------------- 事项 ----------------
@router.get("/items", dependencies=[ADMIN])
def admin_items(q: str = "", dept: str = "", page: int = Query(1, ge=1),
                size: int = Query(20, ge=1, le=100)):
    where, args = ["1=1"], []
    if q:
        where.append("name LIKE %s")
        args.append("%" + q + "%")
    if dept:
        where.append("dept=%s")
        args.append(dept)
    cond = " AND ".join(where)
    total = db.query("SELECT COUNT(*) AS n FROM item WHERE " + cond, tuple(args), one=True)["n"]
    rows = db.query("SELECT id, name, dept, type, url, fetch_date FROM item WHERE " + cond +
                    " ORDER BY id LIMIT %s OFFSET %s", tuple(args) + (size, (page - 1) * size))
    return {"total": total, "page": page, "size": size, "items": rows}


@router.put("/items/{item_id}", dependencies=[ADMIN])
def update_item(item_id: int, body: ItemBody):
    row = db.query("SELECT id FROM item WHERE id=%s", (item_id,), one=True)
    if not row:
        raise HTTPException(status_code=404, detail="事项不存在")
    sets, args = [], []
    for field in ("dept", "type", "url"):
        value = getattr(body, field)
        if value is not None:
            sets.append("%s=%%s" % field)
            args.append(value)
    if not sets:
        raise HTTPException(status_code=400, detail="没有要改的字段")
    db.execute("UPDATE item SET " + ", ".join(sets) + " WHERE id=%s", tuple(args) + (item_id,))
    return db.query("SELECT id, name, dept, type, url FROM item WHERE id=%s", (item_id,), one=True)


# ---------------- 别名 ----------------
@router.get("/aliases", dependencies=[ADMIN])
def aliases():
    rows = db.query("SELECT term, expansions, updated_at FROM alias ORDER BY updated_at DESC")
    for r in rows:
        r["expansions"] = json.loads(r["expansions"])
    return {"total": len(rows), "items": rows}


@router.post("/aliases", dependencies=[ADMIN])
def upsert_alias(body: AliasBody):
    term = body.term.strip()
    if not term or not body.expansions:
        raise HTTPException(status_code=400, detail="别名和扩展词都不能为空")
    db.execute("INSERT INTO alias (term, expansions) VALUES (%s,%s) "
               "ON DUPLICATE KEY UPDATE expansions=VALUES(expansions)",
               (term, json.dumps(body.expansions, ensure_ascii=False)))
    R.reload()                      # 别名变了要重载，否则检索还用旧的
    return {"term": term, "expansions": body.expansions}


@router.delete("/aliases/{term}", dependencies=[ADMIN])
def delete_alias(term: str):
    db.execute("DELETE FROM alias WHERE term=%s", (term,))
    R.reload()
    return {"term": term, "status": "已删除"}


# ---------------- 索引与导入 ----------------
@router.post("/reindex", dependencies=[ADMIN])
def reindex():
    return indexing.rebuild()


@router.post("/import", dependencies=[ADMIN])
def import_guides():
    """重跑导入：补缺的块、刷新事项字段，然后重建向量。"""
    result = ingest.run(reset=False)
    info = indexing.rebuild()
    return {"import": result, "index": info}


# ---------------- 公告 ----------------
@router.get("/notices", dependencies=[ADMIN])
def admin_notices(limit: int = Query(50, ge=1, le=200)):
    rows = db.query("SELECT id, title, category, item_name, publisher, publish_time, "
                    "status, off_time FROM notice ORDER BY id DESC LIMIT %s", (limit,))
    return {"total": len(rows), "items": rows}


@router.post("/notices", dependencies=[ADMIN])
def create_notice(body: NoticeBody, user=ADMIN):
    nid = db.execute(
        "INSERT INTO notice (title, body, category, item_name, publisher, publish_time, status) "
        "VALUES (%s,%s,%s,%s,%s,%s,'已发布')",
        (body.title, body.body, body.category, body.item_name, user["username"], datetime.now()))
    return {"id": nid, "status": "已发布"}


@router.put("/notices/{nid}", dependencies=[ADMIN])
def update_notice(nid: int, body: NoticeBody):
    row = db.query("SELECT id FROM notice WHERE id=%s", (nid,), one=True)
    if not row:
        raise HTTPException(status_code=404, detail="公告不存在")
    db.execute("UPDATE notice SET title=%s, body=%s, category=%s, item_name=%s WHERE id=%s",
               (body.title, body.body, body.category, body.item_name, nid))
    return {"id": nid, "status": "已更新"}


@router.post("/notices/{nid}/offline", dependencies=[ADMIN])
def offline_notice(nid: int):
    row = db.query("SELECT status FROM notice WHERE id=%s", (nid,), one=True)
    if not row:
        raise HTTPException(status_code=404, detail="公告不存在")
    db.execute("UPDATE notice SET status='已下架', off_time=%s WHERE id=%s",
               (datetime.now(), nid))
    return {"id": nid, "status": "已下架"}


@router.post("/notices/{nid}/online", dependencies=[ADMIN])
def online_notice(nid: int):
    db.execute("UPDATE notice SET status='已发布', off_time=NULL WHERE id=%s", (nid,))
    return {"id": nid, "status": "已发布"}


# ---------------- 调试、日志、指标 ----------------
@router.get("/debug", dependencies=[ADMIN])
def debug(q: str = Query(..., min_length=1)):
    """检索调试：两路名次与分数、融合后候选、重排前后对比。"""
    r = R.get_retriever()
    cands, trace = r.search(q, top_k=10)

    def brief(items):
        return [{"item": it, "kind": kind, "score": score} for it, kind, score in items]

    return {
        "query": q,
        "expanded": trace["expanded"],
        "tokens": trace["tokens"],
        "params": {"bm25_top_k": config.BM25_TOP_K, "vec_top_k": config.VEC_TOP_K,
                   "pool": config.POOL_SIZE, "rerank_top_k": config.RERANK_TOP_K,
                   "name_weight": config.NAME_WEIGHT},
        "bm25": brief(trace["bm25"]),
        "vec": brief(trace["vec"]),
        "merged": trace["merged"],
        "reranked": [c.to_dict() for c in cands],
    }


@router.get("/logs", dependencies=[ADMIN])
def logs(limit: int = Query(50, ge=1, le=200), refused: int = -1):
    sql = ("SELECT id, query, top_item, refused, refuse_reason, judge_reason, latency_ms, "
           "citations, checked_result, created_at FROM qa_log")
    args = []
    if refused in (0, 1):
        sql += " WHERE refused=%s"
        args.append(refused)
    sql += " ORDER BY id DESC LIMIT %s"
    args.append(limit)
    return {"items": db.query(sql, tuple(args))}


@router.get("/metrics", dependencies=[ADMIN])
def metrics():
    """运行指标 + 离线评测基线。离线指标由 tools/selftest_rag.py 产出，这里只展示不重算。"""
    total = db.query("SELECT COUNT(*) AS n FROM qa_log", one=True)["n"]
    refused = db.query("SELECT COUNT(*) AS n FROM qa_log WHERE refused=1", one=True)["n"]
    checked = db.query("SELECT checked_result AS r, COUNT(*) AS n FROM qa_log "
                       "WHERE checked_result IS NOT NULL GROUP BY checked_result")
    feedback = {c["r"]: c["n"] for c in checked}
    judged = sum(feedback.values())
    good = feedback.get("对", 0)
    return {
        "runtime": {
            "logs": total,
            "refused": refused,
            "refuse_rate": round(refused / total, 3) if total else 0,
            "checked": judged,
            "pass_rate": round(good / judged, 3) if judged else 0,
            "avg_latency_ms": db.query("SELECT ROUND(AVG(latency_ms)) AS ms FROM qa_log",
                                       one=True)["ms"] or 0,
        },
        "offline": {
            "P@1": 0.981, "R@5": 1.000, "MRR": 0.990,
            "gold_total": 67, "answerable": 52, "no_answer": 15,
            "source": "tools/selftest_rag.py（2026-11-23 在正式工程里复现）",
        },
        "corpus": db.query(
            "SELECT (SELECT COUNT(*) FROM item) AS items, "
            "(SELECT COUNT(*) FROM chunk) AS chunks, "
            "(SELECT COUNT(*) FROM alias) AS aliases, "
            "(SELECT COUNT(*) FROM notice WHERE status='已发布') AS notices", one=True),
    }


# ---------------- 系统状态与自检（给答辩演示用，不是 Swagger） ----------------
@router.get("/health", dependencies=[ADMIN])
def health():
    """一次看清后端靠什么在跑：数据库、两个模型、索引文件、大模型配置、近期延迟。"""
    import platform
    import sys
    import time

    from app.rag import rerank, vect

    t0 = time.time()
    try:
        db.query("SELECT 1 AS ok", one=True)
        db_ok, db_ms = True, int((time.time() - t0) * 1000)
    except Exception as e:
        db_ok, db_ms = False, str(e)

    vec_info = None
    try:
        import numpy as np
        arr = np.load(config.VECTORS, mmap_mode="r")
        vec_info = {"count": int(arr.shape[0]), "dim": int(arr.shape[1]),
                    "file_mb": round(config.VECTORS.stat().st_size / 1024 / 1024, 1)}
    except Exception as e:
        vec_info = {"error": str(e)}

    lat = db.query("SELECT latency_ms AS ms FROM qa_log ORDER BY id DESC LIMIT 50")
    ms = sorted(r["ms"] for r in lat if r["ms"])
    return {
        "runtime": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "cwd": str(config.BASE),
        },
        "database": {"ok": db_ok, "latency_ms": db_ms, "name": config.DB_NAME,
                     "corpus": db.query(
                         "SELECT (SELECT COUNT(*) FROM item) AS items, "
                         "(SELECT COUNT(*) FROM chunk) AS chunks, "
                         "(SELECT COUNT(*) FROM alias) AS aliases", one=True)},
        "models": {
            "embedding": {"name": "bge-small-zh-v1.5", "loaded": vect._MODEL is not None},
            "reranker": {"name": "bge-reranker-base", "loaded": rerank._MODEL is not None},
            "mode": "本地缓存加载，断网可用",
        },
        "index": {"vectors": vec_info, "chunk_vectors_npy": str(config.VECTORS)},
        "llm": {"configured": bool(config.LLM["api_key"]),
                "model": config.LLM["model"] or "-",
                "endpoint": config.LLM["base_url"] or "-"},
        "recent": {"sampled": len(ms),
                   "p50_ms": ms[len(ms) // 2] if ms else 0,
                   "p95_ms": ms[min(len(ms) - 1, int(len(ms) * 0.95))] if ms else 0},
    }


SELFTEST_QUERIES = [
    "失业了能领多久失业金",
    "医保卡里的钱能取出来吗",
    "买新房提取公积金要带什么材料",
]


@router.get("/selftest", dependencies=[ADMIN])
def selftest():
    """跑三条固定查询，把链路每一步的耗时和结果摊开。不调大模型，几秒出结果。"""
    import time

    r = R.get_retriever()
    out = []
    for q in SELFTEST_QUERIES:
        t0 = time.time()
        cands, trace = r.search(q)
        out.append({
            "query": q,
            "expanded": trace["expanded"],
            "ms": int((time.time() - t0) * 1000),
            "top1": cands[0].item if cands else None,
            "top1_kind": cands[0].kind if cands else None,
            "rerank": round(cands[0].rerank, 4) if cands else 0,
            "merged": trace["merged"],
            "bm25_top1": trace["bm25"][0] if trace["bm25"] else None,
            "vec_top1": trace["vec"][0] if trace["vec"] else None,
        })
    avg = sum(x["ms"] for x in out) / len(out)
    return {"queries": out, "avg_ms": int(avg),
            "ok": all(x["top1"] for x in out)}
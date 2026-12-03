"""导办员接口：看待办 → 答复 → 沉淀 FAQ → 抽检 → 统计 → 记录。

系统答不上来的问题会自动进 question 表，导办员在这里处理。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.deps import require
from app.core import db
from app.services import faq

router = APIRouter(prefix="/api/agent", tags=["导办员"])
AGENT = Depends(require("导办员", "管理员"))


class AnswerBody(BaseModel):
    question_id: int
    answer: str
    to_faq: bool = False


class CheckBody(BaseModel):
    log_id: int
    result: str          # 对 / 错 / 不全


@router.get("/questions", dependencies=[AGENT])
def pending_questions():
    rows = db.query("SELECT id, query, guess_item, reason, status, created_at "
                    "FROM question WHERE status='待答复' ORDER BY id")
    return {"total": len(rows), "items": rows}


@router.post("/answer", dependencies=[AGENT])
def answer(body: AnswerBody, user=AGENT):
    if not body.answer.strip():
        raise HTTPException(status_code=400, detail="答复不能为空")
    row = db.query("SELECT query, status FROM question WHERE id=%s", (body.question_id,), one=True)
    if not row:
        raise HTTPException(status_code=404, detail="问题不存在")

    db.execute("UPDATE question SET answer=%s, status='已答复', answered_by=%s, answered_at=%s "
               "WHERE id=%s",
               (body.answer.strip(), user["username"], datetime.now(), body.question_id))
    faq_id = None
    if body.to_faq:
        faq_id = faq.add(row["query"], body.answer, user["username"])
    return {"question_id": body.question_id, "status": "已答复",
            "faq_chunk_id": faq_id, "answered_by": user["username"]}


@router.get("/sample", dependencies=[AGENT])
def sample(n: int = Query(5, ge=1, le=20)):
    """随机抽几条已答的，供质量抽检。"""
    rows = db.query("SELECT id, query, top_item, answer, refused, checked_result "
                    "FROM qa_log WHERE refused=0 AND checked_result IS NULL "
                    "ORDER BY RAND() LIMIT %s", (n,))
    for r in rows:
        r["answer"] = (r["answer"] or "")[:160]
    return {"total": len(rows), "items": rows}


@router.post("/check", dependencies=[AGENT])
def check(body: CheckBody, user=AGENT):
    if body.result not in ("对", "错", "不全"):
        raise HTTPException(status_code=400, detail="结果只能是 对/错/不全")
    row = db.query("SELECT id FROM qa_log WHERE id=%s", (body.log_id,), one=True)
    if not row:
        raise HTTPException(status_code=404, detail="记录不存在")
    db.execute("UPDATE qa_log SET checked_result=%s, checked_by=%s WHERE id=%s",
               (body.result, user["username"], body.log_id))
    return {"log_id": body.log_id, "checked_result": body.result}


@router.get("/stats", dependencies=[AGENT])
def stats():
    total = db.query("SELECT COUNT(*) AS n FROM qa_log", one=True)["n"]
    today = db.query("SELECT COUNT(*) AS n FROM qa_log "
                     "WHERE created_at >= CURDATE()", one=True)["n"]
    refused = db.query("SELECT COUNT(*) AS n FROM qa_log WHERE refused=1", one=True)["n"]
    avg = db.query("SELECT ROUND(AVG(latency_ms)) AS ms FROM qa_log", one=True)["ms"] or 0
    checked = db.query("SELECT checked_result, COUNT(*) AS n FROM qa_log "
                       "WHERE checked_result IS NOT NULL GROUP BY checked_result")
    pending = db.query("SELECT COUNT(*) AS n FROM question WHERE status='待答复'",
                       one=True)["n"]
    hot = db.query("SELECT top_item AS item, COUNT(*) AS n FROM qa_log "
                   "WHERE top_item<>'' GROUP BY top_item ORDER BY n DESC LIMIT 5")
    return {"total_logs": total, "today": today,
            "refused": refused, "refuse_rate": round(refused / total, 3) if total else 0,
            "avg_latency_ms": avg, "pending_questions": pending,
            "checked": checked, "hot_items": hot}


@router.get("/records", dependencies=[AGENT])
def records(limit: int = Query(20, ge=1, le=100), refused: int = -1):
    sql = ("SELECT id, query, top_item, refused, latency_ms, checked_result, created_at "
           "FROM qa_log")
    args = []
    if refused in (0, 1):
        sql += " WHERE refused=%s"
        args.append(refused)
    sql += " ORDER BY id DESC LIMIT %s"
    args.append(limit)
    rows = db.query(sql, tuple(args))
    return {"total": len(rows), "items": rows}
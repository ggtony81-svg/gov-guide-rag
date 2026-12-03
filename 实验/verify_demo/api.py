"""FastAPI 接口层（只做冒烟验证，不做页面）。

任务书里后端写的是 FastAPI，所以后端接口必须真能起来。这里开的口子：
健康检查、登录、检索调试、公告列表与发布、订阅与提醒。
"""
from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel

import auth
import common

app = FastAPI(title="政务服务智能导办 - 技术验证接口", version="0.1")

_R = None


def retriever():
    global _R
    if _R is None:
        from rag import Retriever
        _R = Retriever()
    return _R


class LoginBody(BaseModel):
    username: str
    password: str


class NoticeBody(BaseModel):
    title: str
    body: str
    category: str = "通知"
    item_name: str = ""


@app.get("/health")
def health():
    return {"status": "ok", "service": "gov-guide-rag-demo"}


@app.post("/api/login")
def login(body: LoginBody):
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT username, password_hash, role FROM account WHERE username=%s",
                        (body.username,))
            row = cur.fetchone()
    finally:
        conn.close()
    if not row or not auth.check_password(body.password, row[1]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = auth.issue_token(row[0], row[2])
    return {"token": token, "username": row[0], "role": row[2]}


@app.post("/api/logout")
def logout(x_token: str = Header(default="")):
    """退出登录：把 token 作废，之后带这个 token 访问一律 401。"""
    u = auth.who(x_token)
    if not u:
        raise HTTPException(status_code=401, detail="未登录或登录已失效")
    auth.revoke(x_token)
    return {"username": u["username"], "status": "已退出"}


@app.get("/api/search")
def search(q: str = Query(..., min_length=1), top_k: int = 5):
    """检索调试接口：把两路召回和重排的分数一起返回。"""
    cands, _trace = retriever().search(q, top_k=top_k)
    return {
        "query": q,
        "results": [
            {"item": c.item, "kind": c.kind, "dept": c.dept,
             "bm25": round(c.bm25, 3), "vec": round(c.vec, 4), "rerank": round(c.rerank, 4)}
            for c in cands
        ],
    }


@app.get("/api/notices")
def notices(limit: int = 20):
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title, category, item_name, publisher, publish_time, status "
                        "FROM notice ORDER BY id DESC LIMIT %s", (limit,))
            rows = cur.fetchall()
    finally:
        conn.close()
    return {"total": len(rows),
            "items": [{"id": r[0], "title": r[1], "category": r[2], "item": r[3],
                       "publisher": r[4], "time": str(r[5]), "status": r[6]} for r in rows]}


@app.post("/api/notices")
def publish_notice(body: NoticeBody, x_token: str = Header(default="")):
    """发布公告，只允许管理员调用——这是登录存在的理由。"""
    u = auth.who(x_token)
    if not u:
        raise HTTPException(status_code=401, detail="请先登录")
    if u["role"] != "管理员":
        raise HTTPException(status_code=403, detail="只有管理员可以发布公告")
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO notice (title, body, category, item_name, publisher, "
                        "publish_time, status) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        (body.title, body.body, body.category, body.item_name,
                         u["username"], now, "已发布"))
            nid = cur.lastrowid
    finally:
        conn.close()
    return {"id": nid, "title": body.title, "status": "已发布", "publisher": u["username"]}


# ==================== 导办员：管质量 ====================

def _need_agent(token, role_allow=("导办员",)):
    u = auth.who(token)
    if not u:
        raise HTTPException(status_code=401, detail="请先登录")
    if u["role"] not in role_allow:
        raise HTTPException(status_code=403, detail="需要%s权限" % "/".join(role_allow))
    return u


class AnswerBody(BaseModel):
    question_id: int
    answer: str
    to_faq: bool = False          # 提交时顺带沉淀成常见问题


class CheckBody(BaseModel):
    log_id: int
    result: str                   # 对 / 错 / 不全


@app.get("/api/agent/questions")
def pending_questions(x_token: str = Header(default="")):
    """功能1：看待答复问题。"""
    _need_agent(x_token)
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, query, guess_item, reason, status, created_at "
                        "FROM question WHERE status='待答复' ORDER BY id")
            rows = cur.fetchall()
    finally:
        conn.close()
    return {"total": len(rows),
            "items": [{"id": r[0], "query": r[1], "guess_item": r[2],
                       "reason": r[3], "status": r[4], "time": str(r[5])} for r in rows]}


@app.post("/api/agent/answer")
def answer_question(body: AnswerBody, x_token: str = Header(default="")):
    """功能2：答复问题。顺带可沉淀成常见问题。"""
    u = _need_agent(x_token)
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT query FROM question WHERE id=%s", (body.question_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="问题不存在")
            cur.execute("UPDATE question SET answer=%s, status='已答复', answered_by=%s, "
                        "answered_at=%s WHERE id=%s",
                        (body.answer, u["username"], now, body.question_id))
            faq_id = None
            if body.to_faq:
                # 功能3：沉淀成常见问题——写进 chunk 表，类型标「常见问题」
                cur.execute(
                    "INSERT INTO chunk (item_name, kind, text, url, dept) VALUES (%s,%s,%s,%s,%s)",
                    ("常见问题", "常见问题", "【%s】%s" % (row[0], body.answer), "", "导办员"))
                faq_id = cur.lastrowid
    finally:
        conn.close()
    return {"question_id": body.question_id, "status": "已答复",
            "faq_chunk_id": faq_id, "answered_by": u["username"]}


@app.get("/api/agent/sample")
def sample_logs(n: int = 5, x_token: str = Header(default="")):
    """功能4（上半）：随机抽几条已答的，供抽检。"""
    _need_agent(x_token)
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, query, top_item, answer, refused, checked_result "
                        "FROM qa_log WHERE refused=0 ORDER BY RAND() LIMIT %s", (n,))
            rows = cur.fetchall()
    finally:
        conn.close()
    return {"total": len(rows),
            "items": [{"id": r[0], "query": r[1], "top_item": r[2],
                       "answer": (r[3] or "")[:80], "refused": r[4],
                       "checked": r[5]} for r in rows]}


@app.post("/api/agent/check")
def check_log(body: CheckBody, x_token: str = Header(default="")):
    """功能4（下半）：标记抽检结果。"""
    u = _need_agent(x_token)
    if body.result not in ("对", "错", "不全"):
        raise HTTPException(status_code=400, detail="结果只能是 对/错/不全")
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE qa_log SET checked_result=%s, checked_by=%s WHERE id=%s",
                        (body.result, u["username"], body.log_id))
    finally:
        conn.close()
    return {"log_id": body.log_id, "checked_result": body.result, "checked_by": u["username"]}


@app.get("/api/agent/stats")
def hot_items(limit: int = 5, x_token: str = Header(default="")):
    """功能5：按事项统计咨询量。"""
    _need_agent(x_token)
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT top_item, COUNT(*) AS n FROM qa_log "
                        "WHERE top_item IS NOT NULL AND top_item<>'' "
                        "GROUP BY top_item ORDER BY n DESC LIMIT %s", (limit,))
            rows = cur.fetchall()
            cur.execute("SELECT COUNT(*) FROM qa_log")
            total = cur.fetchone()[0]
    finally:
        conn.close()
    return {"total_logs": total,
            "items": [{"item": r[0], "count": r[1]} for r in rows]}


@app.get("/api/agent/records")
def records(limit: int = 20, x_token: str = Header(default="")):
    """功能7：看问答记录。"""
    _need_agent(x_token)
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, query, top_item, refused, created_at FROM qa_log "
                        "ORDER BY id DESC LIMIT %s", (limit,))
            rows = cur.fetchall()
    finally:
        conn.close()
    return {"total": len(rows),
            "items": [{"id": r[0], "query": r[1], "top_item": r[2],
                       "refused": bool(r[3]), "time": str(r[4])} for r in rows]}


@app.get("/api/items")
def search_items(q: str = "", dept: str = "", limit: int = 20,
                 x_token: str = Header(default="")):
    """功能6：查事项（导办员答复时参考，管理员也能用）。"""
    _need_agent(x_token, role_allow=("导办员", "管理员"))
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            sql = "SELECT name, dept, type, url FROM item WHERE 1=1"
            args = []
            if q:
                sql += " AND name LIKE %s"
                args.append("%" + q + "%")
            if dept:
                sql += " AND dept=%s"
                args.append(dept)
            sql += " LIMIT %s"
            args.append(limit)
            cur.execute(sql, args)
            rows = cur.fetchall()
    finally:
        conn.close()
    return {"total": len(rows),
            "items": [{"name": r[0], "dept": r[1], "type": r[2], "url": r[3]} for r in rows]}
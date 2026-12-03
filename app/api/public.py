"""群众端接口：事项导航、详情、公告、检索调试、智能问答。

群众不登录，所以这组接口全部匿名可访问。
"""
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.core import db
from app.rag import retriever as R
from app.services import guide as guide_svc
from app.services import materials as mat
from app.services import qa

router = APIRouter(prefix="/api", tags=["群众端"])

KIND_ORDER = ("概览", "受理条件", "申请材料", "办理流程", "设定依据")


class AskBody(BaseModel):
    query: str
    use_cache: bool = True


class GuideBody(BaseModel):
    query: str
    top_n: int = 3


class CheckBody(BaseModel):
    item: str
    owned: list[str] = []


@router.get("/meta")
def meta():
    """筛选项与总量，首页和列表页都用它。"""
    try:
        depts = db.query("SELECT dept, COUNT(*) AS n FROM item GROUP BY dept ORDER BY n DESC")
        types = db.query("SELECT type, COUNT(*) AS n FROM item GROUP BY type ORDER BY n DESC")
        counts = db.query("SELECT (SELECT COUNT(*) FROM item) AS items, "
                          "(SELECT COUNT(*) FROM chunk) AS chunks, "
                          "(SELECT COUNT(*) FROM alias) AS aliases, "
                          "(SELECT COUNT(*) FROM notice WHERE status='已发布') AS notices",
                          one=True)
    except Exception as e:
        raise HTTPException(status_code=503, detail="数据库未就绪：%s" % e)
    return {"counts": counts, "depts": depts, "types": types}


@router.get("/items")
def list_items(q: str = "", dept: str = "", type: str = "",
               page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
    where, args = ["1=1"], []
    if q:
        where.append("name LIKE %s")
        args.append("%" + q + "%")
    if dept:
        where.append("dept=%s")
        args.append(dept)
    if type:
        where.append("type=%s")
        args.append(type)
    cond = " AND ".join(where)
    total = db.query("SELECT COUNT(*) AS n FROM item WHERE " + cond, args, one=True)["n"]
    rows = db.query(
        "SELECT name, dept, type, url, fetch_date FROM item WHERE " + cond +
        " ORDER BY name LIMIT %s OFFSET %s", args + [size, (page - 1) * size])
    return {"total": total, "page": page, "size": size, "items": rows}


@router.get("/items/{name}")
def item_detail(name: str):
    item = db.query("SELECT name, dept, type, city, url, fetch_date FROM item WHERE name=%s",
                    (name,), one=True)
    if not item:
        raise HTTPException(status_code=404, detail="没有这个事项")
    chunks = db.query("SELECT kind, text, url FROM chunk WHERE item_name=%s", (name,))
    chunks.sort(key=lambda c: KIND_ORDER.index(c["kind"]) if c["kind"] in KIND_ORDER else 99)
    notices = db.query(
        "SELECT id, title, category, publish_time FROM notice "
        "WHERE status='已发布' AND item_name=%s ORDER BY publish_time DESC LIMIT 5", (name,))
    return {"item": item, "chunks": chunks, "notices": notices}


@router.get("/notices")
def list_notices(limit: int = Query(20, ge=1, le=100), category: str = ""):
    if category:
        rows = db.query("SELECT id, title, category, item_name, publisher, publish_time "
                        "FROM notice WHERE status='已发布' AND category=%s "
                        "ORDER BY publish_time DESC, id DESC LIMIT %s", (category, limit))
    else:
        rows = db.query("SELECT id, title, category, item_name, publisher, publish_time "
                        "FROM notice WHERE status='已发布' "
                        "ORDER BY publish_time DESC, id DESC LIMIT %s", (limit,))
    return {"total": len(rows), "items": rows}


@router.get("/notices/{nid}")
def notice_detail(nid: int):
    row = db.query("SELECT id, title, body, category, item_name, publisher, publish_time "
                   "FROM notice WHERE id=%s AND status='已发布'", (nid,), one=True)
    if not row:
        raise HTTPException(status_code=404, detail="公告不存在或已下架")
    return row


@router.get("/search")
def search(q: str = Query(..., min_length=1), top_k: int = Query(5, ge=1, le=20)):
    """检索调试：把别名扩展、两路分数、重排结果一起返回。

    答辩时这一页就是「流程是啥」的答案，不靠嘴讲。
    """
    cands, trace = R.get_retriever().search(q, top_k=top_k)
    return {"query": q, "trace": trace,
            "results": [c.to_dict(with_text=False) for c in cands]}


@router.post("/ask")
def ask(body: AskBody):
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="问题不能为空")
    try:
        return qa.ask(body.query.strip(), use_cache=body.use_cache)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/guide")
def guide(body: GuideBody):
    """口语化导办：只跑检索，不调大模型，回答「要办的是哪件事」。"""
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="请描述要办的事")
    return guide_svc.guide(body.query.strip(), top_n=max(1, min(body.top_n, 5)))


@router.get("/items/{name}/materials")
def item_materials(name: str):
    data = mat.load(name)
    if not data["item"]:
        raise HTTPException(status_code=404, detail="没有这个事项")
    return data


@router.post("/materials/check")
def check_materials(body: CheckBody):
    data = mat.load(body.item)
    if not data["item"]:
        raise HTTPException(status_code=404, detail="没有这个事项")
    ok, missing = mat.check(data["materials"], body.owned)
    return {"item": body.item, "materials": data["materials"], "ok": ok, "missing": missing,
            "missing_required": [m for m in missing if m["required"]],
            "text": mat.check_text(body.item, data["materials"], ok, missing)}


@router.get("/items/{name}/materials/export", response_class=PlainTextResponse)
def export_materials(name: str, owned: str = ""):
    """导出材料清单：前端用 <a download> 直接存成 .txt。"""
    data = mat.load(name)
    if not data["item"]:
        raise HTTPException(status_code=404, detail="没有这个事项")
    ok, missing = mat.check(data["materials"], owned.split(",") if owned else [])
    text = mat.export_text(name, data["materials"], ok, missing)
    # 中文文件名必须按 RFC 5987 编码，否则响应头按 latin-1 编码会直接 500
    from urllib.parse import quote
    fname = quote("%s-材料清单.txt" % name)
    return PlainTextResponse(text, headers={
        "Content-Disposition": "attachment; filename=materials.txt; filename*=UTF-8''" + fname})
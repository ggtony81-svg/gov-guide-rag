"""FastAPI 入口。

启动：在工程根目录执行
    python -m uvicorn app.main:app --reload --port 8000
接口文档：前端 /apidoc（有排版，答辩用）；/docs 是 Swagger 原始页，调试用。
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.api import admin, agent, auth, public

TAGS = [
    {"name": "群众端", "description": "匿名可访问：事项查询、详情、智能导办、指南问答、拒答、材料核对、公告。"},
    {"name": "登录", "description": "导办员与管理员共用；成功返回 token，后续请求放在 X-Token 请求头，12 小时过期。"},
    {"name": "导办员", "description": "需要导办员或管理员 token：待答复、答复、FAQ 沉淀、抽检、统计、问答记录。"},
    {"name": "管理员", "description": "需要管理员 token：事项/别名/公告维护、导入与重建索引、检索调试、日志与系统状态。"},
    {"name": "系统", "description": "健康检查。"},
]

# 接口中文名：FastAPI 默认拿函数名当 summary，会出现 list_items / ask 这类英文，
# 这里统一覆盖，前端「接口文档」页直接读 summary。
SUMMARIES = {
    ("get", "/api/meta"): "筛选项与总量",
    ("get", "/api/items"): "事项列表（分页/筛选）",
    ("get", "/api/items/{name}"): "事项详情（五类块）",
    ("get", "/api/items/{name}/materials"): "解析材料清单",
    ("post", "/api/materials/check"): "核对缺件",
    ("get", "/api/items/{name}/materials/export"): "导出材料清单（txt）",
    ("get", "/api/notices"): "公告列表",
    ("get", "/api/notices/{nid}"): "公告详情",
    ("get", "/api/search"): "检索调试（公开版）",
    ("post", "/api/ask"): "指南问答（带引用/拒答）",
    ("post", "/api/guide"): "口语化导办（top-3）",
    ("post", "/api/auth/login"): "登录",
    ("post", "/api/auth/logout"): "退出登录",
    ("get", "/api/auth/me"): "当前登录用户",
    ("get", "/api/agent/questions"): "待答复问题",
    ("post", "/api/agent/answer"): "答复问题（可沉淀 FAQ）",
    ("get", "/api/agent/sample"): "随机抽检样例",
    ("post", "/api/agent/check"): "标记抽检结果",
    ("get", "/api/agent/stats"): "咨询统计",
    ("get", "/api/agent/records"): "问答记录",
    ("get", "/api/admin/items"): "事项列表（含未公开字段）",
    ("put", "/api/admin/items/{item_id}"): "修改事项",
    ("get", "/api/admin/aliases"): "别名列表",
    ("post", "/api/admin/aliases"): "新增/更新别名",
    ("delete", "/api/admin/aliases/{term}"): "删除别名",
    ("post", "/api/admin/reindex"): "重建检索索引",
    ("post", "/api/admin/import"): "重新导入指南",
    ("get", "/api/admin/notices"): "公告列表（含已下架）",
    ("post", "/api/admin/notices"): "发布公告",
    ("put", "/api/admin/notices/{nid}"): "编辑公告",
    ("post", "/api/admin/notices/{nid}/offline"): "下架公告",
    ("post", "/api/admin/notices/{nid}/online"): "重新上架",
    ("get", "/api/admin/debug"): "检索调试（两路分数/重排）",
    ("get", "/api/admin/logs"): "问答日志",
    ("get", "/api/admin/metrics"): "运行指标",
    ("get", "/api/admin/health"): "系统状态",
    ("get", "/api/admin/selftest"): "一键自检",
    ("get", "/api/health"): "健康检查",
}

app = FastAPI(
    title="政务服务智能导办与信息发布系统",
    description=(
        "基于 RAG 的市级办事指南导办系统。\n\n"
        "**检索链路**：别名扩展 → BM25 + bge 向量两路召回 → CrossEncoder 重排 → "
        "大模型只依据证据生成（带 [n] 引用）→ 证据不足拒答并转人工。\n\n"
        "**技术栈**：Python / FastAPI / MySQL 8.0 / BM25(jieba) / bge 向量 / "
        "CrossEncoder / 大模型 API / Vue3 + Element Plus。"
    ),
    version="0.2.0",
    openapi_tags=TAGS,
)

# 前端开发服务器（Vite 5174）跨域用；同源部署时这段可以删
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:5174", "http://127.0.0.1:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(public.router)
app.include_router(auth.router)
app.include_router(agent.router)
app.include_router(admin.router)


@app.on_event("startup")
def warmup():
    """后台预加载两个模型：不预热的话，演示时第一条问题要等 15 秒。"""
    import threading

    def run():
        try:
            import time
            t0 = time.time()
            from app.rag import rerank, vect
            vect.model()
            rerank.load()
            # 顺带把 BM25 索引和一次检索也跑掉：第一条问题不再现建索引
            from app.rag.retriever import get_retriever
            get_retriever().search("医保")
            print("[warmup] 模型与索引已加载，%.1fs" % (time.time() - t0), flush=True)
        except Exception as e:                    # 预热失败不影响服务
            print("[warmup] 失败：%s" % e, flush=True)

    threading.Thread(target=run, daemon=True).start()


@app.get("/api/health", tags=["系统"], summary="健康检查")
def health():
    """返回服务名与版本，用于确认后端是否起来。"""
    return {"status": "ok", "service": "gov-guide-rag", "version": "0.2.0"}


def _openapi():
    """在默认 schema 上补中文 summary，供前端接口文档页渲染。"""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version,
                         description=app.description, routes=app.routes, tags=TAGS)
    for path, methods in schema.get("paths", {}).items():
        for method, op in methods.items():
            summary = SUMMARIES.get((method, path))
            if summary:
                op["summary"] = summary
    app.openapi_schema = schema
    return schema


app.openapi = _openapi
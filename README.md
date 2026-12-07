# 基于 RAG 的政务服务智能导办与信息发布系统

本科毕业设计（2027 届）。用市级公开办事指南做知识库，群众用日常说法问“我要办什么事”，
系统给出事项、部门、窗口、材料、时限和依据原文，每条答案带出处，指南里没有的直接拒答并转人工。

题目、任务书、开题报告已定稿；技术栈锁定 8 项，不加不减。

## 现在能跑什么

| 能力 | 状态 | 入口 |
|---|---|---|
| 建库导入（60 事项 / 241 知识块 / 45 别名） | 已通 | `python tools/init_db.py` |
| 检索链路（别名扩展 → BM25 + 向量 → 重排） | 已通，P@1 0.981 / R@5 1.000 / MRR 0.990 | `python tools/selftest_rag.py` |
| 问答生成（带 `[n]` 引用） | 已通 | `POST /api/ask` |
| 超范围拒答并转人工 | 已通 | `POST /api/ask` 的 `refused` |
| 关联公告注入答案 | 已通 | 问与公告相关的事项 |
| 检索调试（两路分数、重排前后） | 已通 | `GET /api/search?q=...` |
| 事项/公告浏览接口 | 已通 | `GET /api/items`、`GET /api/notices` |
| 口语化导办（top-3 事项，只检索不生成） | 已通 | `POST /api/guide`、`/guide` 页 |
| 材料清单核对与导出 | 已通 | 事项详情 →「申请材料」勾选算缺件、导出 txt |
| Vue 前端（群众端 7 页 + 登录 + 工作台 + 后台） | 已通 | `cd web && pnpm dev` → http://127.0.0.1:5174 |
| 登录与角色（导办员 / 管理员） | 已通 | 账号 `agent` / `admin`，密码均 `123456` |
| 导办员 8 条（待办/答复/FAQ/抽检/统计/记录/事项） | 已通 | `/agent` |
| 管理员 8 条（导入/事项/别名/索引/公告/调试/日志） | 已通 | `/admin` |
| 系统状态页（数据库/模型/索引/自检，答辩演示后端用） | 已通 | `/admin` →「系统状态」 |
| 接口文档页（有排版，38 个接口按角色分组） | 已通 | `/apidoc`（`/docs` 仅开发调试用） |

## 目录

```
app/                后端（FastAPI）
  core/             配置、MySQL 访问、登录
  rag/              bm25 / 向量 / 重排 / 检索管道 / 生成 / 判定
  api/              接口层（群众端 / 登录 / 导办员 / 管理员）
  services/         问答编排、索引重建
  schema.sql        8 张表
tools/              init_db.py（建库导入）、selftest_rag.py（检索回归）
docs/               系统设计、数据源说明
data/               指南原文与索引（不提交，可重建）
实验/               技术验证 demo 与评测脚本（历史证据，勿删）
memory/             工作记忆（当前状态、工程日志、踩坑记录）
web/                前端（Vue 3 + Element Plus，11 个页面：群众端 7 + 登录 + 工作台 + 后台 + 接口文档）
```

## 快速开始

环境：Python 3.11+、MySQL 8.0、Node 18+（前端阶段才需要）。

```bash
# 1. 配置密钥（复制后填自己的）
copy .env.example .env      # Windows
# LLM_BASE_URL / LLM_MODEL / LLM_API_KEY 必填

# 2. 建库、建表、导入指南（新库 gov_guide，不动旧库）
python tools/init_db.py

# 3. 起服务
python -m uvicorn app.main:app --reload --port 8000
# 接口文档：http://127.0.0.1:8000/docs

# 4. 检索回归（必须与基线一致再往下做）
python tools/selftest_rag.py

# 5. 前端（另开一个窗口）
cd web
pnpm install
pnpm dev            # http://127.0.0.1:5174，/api 已代理到 8000
```

试一条：

```bash
curl -X POST http://127.0.0.1:8000/api/ask ^
  -H "Content-Type: application/json" ^
  -d "{\"query\":\"医保卡里的钱能取出来吗\"}"
```

## 技术栈（锁定，2026-11-14）

Python 3.11 · FastAPI · Vue 3 + Element Plus · BM25（jieba）· bge 中文向量（sentence-transformers）
· CrossEncoder 重排 · 大模型 API（DeepSeek）· MySQL 8.0（向量索引本地 npy 持久化）

不引入 LangChain、向量数据库、ORM、JWT、Redis——用不上，也会让“哪部分是自己做的”说不清。
明细见 [技术清单-锁死版.md](技术清单-锁死版.md)。

## 数据来源与合规

- 只采集江苏政务服务网苏州市级库（`webId=3`）的**公开办事指南**，逐条记录事项 URL 与抓取日期。
- 不采集个人信息，不接入办件系统，不代办；指南里没有的事项一律拒答并建议转 12345 或窗口。
- 普通护照、户口迁移、身份证、结婚登记等无指南页的事项不做，导办时走转人工。
- 演示用公告在正文里标注“演示数据”，不作为办事依据。

## 文档

- [系统设计 v1](docs/系统设计-v1.md)：24 条功能点对账、表结构、RAG 链路、自研点与消融对应
- [交付清单](交付清单.md)：从数据到答辩的全量检查项
- [技术清单（锁死）](技术清单-锁死版.md)：8 项技术各自干什么、答辩 5 问
- [当前状态](memory/00-当前状态.md) · [工程日志](memory/01-工程日志.md) · [踩坑记录](memory/05-踩坑记录.md)

## 已知限制

- 单次问答 P50 约 4.5 秒（纯 CPU 跑 CrossEncoder），前端会做分步提示，不假装很快。
- 本机 5173 端口被系统拒绝监听（bind EACCES），前端固定用 5174；换机器若 5174 也冲突，改 `web/vite.config.js` 的 `server.port` 即可。
- 登录 token 存 MySQL 的 `session` 表，12 小时过期，后端重启后仍有效；只用于后台两个角色，群众端不登录。
- 60 个事项覆盖 11 个部门，指南字段有缺（办理流程覆盖率 28%、材料表 51/60），缺的字段不编。
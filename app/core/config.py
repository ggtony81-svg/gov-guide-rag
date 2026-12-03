"""全局配置：路径、数据库、模型、大模型 API。

只在这个文件里读环境变量和 .env，其它模块一律 `from app.core import config`。
路径全部由文件位置推出，不写死盘符——换台机器也能跑。
"""
import os
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]          # E:\毕业设计
DATA = BASE / "data"
CHUNKS = DATA / "processed" / "chunks.jsonl"
ALIAS = DATA / "processed" / "aliases.json"
VECTORS = DATA / "index" / "chunk_vectors.npy"
GOLD = DATA / "gold" / "queries.jsonl"
CACHE_DIR = DATA / "cache"

# ---------- MySQL ----------
# 正式库与 11/13 的验证库分开：verify_demo 的证据要留得住。
DB = dict(
    host=os.getenv("GOV_DB_HOST", "127.0.0.1"),
    port=int(os.getenv("GOV_DB_PORT", "3306")),
    user=os.getenv("GOV_DB_USER", "root"),
    password=os.getenv("GOV_DB_PASSWORD", "123456"),
    charset="utf8mb4",
    autocommit=True,
)
DB_NAME = os.getenv("GOV_DB_NAME", "gov_guide")


def _read_env(path):
    env = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"')
    return env


# 密钥优先读工程根目录 .env；没有就退回技术验证时用的那份（已 gitignore）
_FILE_ENV = _read_env(BASE / ".env") or _read_env(BASE / "实验" / "gov_guides" / ".env")

LLM = dict(
    base_url=(_FILE_ENV.get("LLM_BASE_URL") or os.getenv("LLM_BASE_URL", "")).rstrip("/"),
    model=_FILE_ENV.get("LLM_MODEL") or os.getenv("LLM_MODEL", ""),
    api_key=_FILE_ENV.get("LLM_API_KEY") or os.getenv("LLM_API_KEY", ""),
)

# ---------- 检索参数（与技术验证一致，改这里等于改实验条件，要同步论文） ----------
POOL_SIZE = 15        # 两路各取 10，并集后截断
BM25_TOP_K = 10
VEC_TOP_K = 10
RERANK_TOP_K = 5
NAME_WEIGHT = 0.8     # 事项名命中在 BM25 里的权重

for _d in (CACHE_DIR,):
    _d.mkdir(parents=True, exist_ok=True)
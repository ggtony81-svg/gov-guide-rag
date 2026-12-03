"""技术验证 demo 的公共配置。

技术栈严格限定在任务书《二、相关技术》里写的那几项：
Python + FastAPI + MySQL 8.0 + BM25 + bge 中文向量模型 + CrossEncoder 重排 + 大语言模型 API。
不引入任务书以外的框架：不用 LangChain、不用向量数据库、不用 SQLite、不用 ORM。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(os.path.dirname(HERE))          # E:\毕业设计
GOV = os.path.join(BASE, "实验", "gov_guides")
sys.path.insert(0, GOV)                                 # 复用已跑通的检索模块

DATA = os.path.join(BASE, "data")
CHUNKS = os.path.join(DATA, "processed", "chunks.jsonl")
ALIAS = os.path.join(DATA, "processed", "aliases.json")
VEC = os.path.join(DATA, "index", "chunk_vectors.npy")
GOLD = os.path.join(DATA, "gold", "queries.jsonl")
OUT = os.path.join(HERE, "out")

DBNAME = "gov_guides"
MYSQL = dict(
    host="127.0.0.1",
    port=3306,
    user="root",
    password=os.environ.get("MYSQL_PASSWORD", "123456"),
    charset="utf8mb4",
    autocommit=True,
)


def connect(db=DBNAME):
    """连 MySQL；不指定库时用于建库。"""
    import pymysql
    return pymysql.connect(database=db, **MYSQL)


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

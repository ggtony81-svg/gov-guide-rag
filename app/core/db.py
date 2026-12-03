"""MySQL 访问层：pymysql 短连接 + 两个小助手。

不引 ORM——任务书技术栈只有 MySQL，SQL 直接写，答辩时每一句都能解释。
"""
import pymysql
from pymysql.cursors import DictCursor

from . import config


def connect(db=None):
    kw = dict(config.DB)
    kw["database"] = db or config.DB_NAME
    return pymysql.connect(**kw)


def query(sql, args=(), one=False):
    """查：返回 list[dict]（one=True 时返回单条或 None）。"""
    conn = connect()
    try:
        with conn.cursor(DictCursor) as cur:
            # 有参数才走占位符替换；否则 SQL 里的 LIKE '%x%' 会被当成格式串
            cur.execute(sql, args) if args else cur.execute(sql)
            rows = cur.fetchall()
    finally:
        conn.close()
    return (rows[0] if rows else None) if one else list(rows)


def execute(sql, args=()):
    """写：返回自增 id（无则 0）。"""
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args) if args else cur.execute(sql)
            return cur.lastrowid or 0
    finally:
        conn.close()


def executemany(sql, rows):
    if not rows:
        return 0
    conn = connect()
    try:
        with conn.cursor() as cur:
            return cur.executemany(sql, rows)
    finally:
        conn.close()
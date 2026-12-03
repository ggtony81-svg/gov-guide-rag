"""指南导入：建库、建表、把 chunks.jsonl / aliases.json 写进 MySQL。

命令行（tools/init_db.py）和管理员接口用的是同一套函数，
避免「网页导入」和「脚本导入」两套逻辑各走各的。
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

import pymysql

from app.core import config, security

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "app" / "schema.sql"


def server_conn():
    kw = {k: v for k, v in config.DB.items() if k != "database"}
    return pymysql.connect(**kw)


def ensure_database(reset=False):
    conn = server_conn()
    try:
        with conn.cursor() as cur:
            if reset:
                cur.execute("DROP DATABASE IF EXISTS `%s`" % config.DB_NAME)
            cur.execute("CREATE DATABASE IF NOT EXISTS `%s` DEFAULT CHARSET utf8mb4"
                        % config.DB_NAME)
    finally:
        conn.close()


def create_tables():
    sql = SCHEMA.read_text(encoding="utf-8")
    body = "\n".join(ln for ln in sql.splitlines() if not ln.strip().startswith("--"))
    statements = [s.strip() for s in body.split(";") if s.strip()]
    conn = pymysql.connect(database=config.DB_NAME, **config.DB)
    try:
        with conn.cursor() as cur:
            for st in statements:
                cur.execute(st)
    finally:
        conn.close()
    return len(statements)


def load_items_and_chunks():
    """只补缺的块：已有 (item_name, kind) 不重复插，避免把管理员手工改的内容冲掉。"""
    chunks = [json.loads(line) for line in open(config.CHUNKS, encoding="utf-8") if line.strip()]
    items, seen = [], set()
    for c in chunks:
        if c["item"] in seen:
            continue
        seen.add(c["item"])
        items.append((c["item"], c.get("dept", ""), c.get("type", ""),
                      c.get("city", "苏州"), c.get("url", ""), c.get("fetch_date")))

    conn = pymysql.connect(database=config.DB_NAME, **config.DB)
    try:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO item (name, dept, type, city, url, fetch_date) "
                "VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE "
                "dept=VALUES(dept), type=VALUES(type), url=VALUES(url), "
                "fetch_date=VALUES(fetch_date)", items)

            cur.execute("SELECT item_name, kind FROM chunk")
            exist = set(cur.fetchall())
            new = [(c["item"], c["kind"], c["text"], c.get("url", ""), c.get("dept", ""), i)
                   for i, c in enumerate(chunks) if (c["item"], c["kind"]) not in exist]
            cur.executemany(
                "INSERT INTO chunk (item_name, kind, text, url, dept, seq) "
                "VALUES (%s,%s,%s,%s,%s,%s)", new)

            aliases = json.load(open(config.ALIAS, encoding="utf-8"))
            rows = [(k, json.dumps(v, ensure_ascii=False)) for k, v in aliases.items()
                    if not k.startswith("_")]
            cur.executemany(
                "INSERT INTO alias (term, expansions) VALUES (%s,%s) "
                "ON DUPLICATE KEY UPDATE expansions=VALUES(expansions)", rows)
            return len(items), len(new), len(rows)
    finally:
        conn.close()


def seed_accounts():
    conn = pymysql.connect(database=config.DB_NAME, **config.DB)
    rows = [("admin", security.hash_password("123456"), "管理员"),
            ("agent", security.hash_password("123456"), "导办员")]
    try:
        with conn.cursor() as cur:
            cur.executemany("INSERT IGNORE INTO account (username, password_hash, role) "
                            "VALUES (%s,%s,%s)", rows)
    finally:
        conn.close()


def seed_demo_notice():
    """一条演示公告，正文写明是演示数据。只在公告表为空时插。"""
    conn = pymysql.connect(database=config.DB_NAME, **config.DB)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM notice")
            if cur.fetchone()[0]:
                return 0
            cur.execute("SELECT name FROM item WHERE name LIKE %s LIMIT 1", ("%提取住房公积金%",))
            row = cur.fetchone()
            cur.execute(
                "INSERT INTO notice (title, body, category, item_name, publisher, "
                "publish_time, status) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                ("住房公积金提取材料清单调整（演示数据）",
                 "本公告为系统演示数据，用于验证「公告→问答→答案带最新通知」这条链路，"
                 "不作为办事依据。实际材料以政务服务网办事指南为准。",
                 "通知", row[0] if row else "", "admin",
                 datetime.now() - timedelta(days=2), "已发布"))
            return 1
    finally:
        conn.close()


def run(reset=False):
    ensure_database(reset=reset)
    n_tables = create_tables()
    n_items, n_chunks, n_alias = load_items_and_chunks()
    seed_accounts()
    n_notice = seed_demo_notice()

    from app.core import db
    stat = db.query(
        "SELECT (SELECT COUNT(*) FROM item) AS items, (SELECT COUNT(*) FROM chunk) AS chunks, "
        "(SELECT COUNT(*) FROM alias) AS aliases, (SELECT COUNT(*) FROM account) AS accounts, "
        "(SELECT COUNT(*) FROM notice) AS notices", one=True)
    return {"tables": n_tables, "new_items": n_items, "new_chunks": n_chunks,
            "new_aliases": n_alias, "new_notices": n_notice, "total": stat}
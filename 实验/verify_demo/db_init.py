"""把 60 个事项 / 241 个知识块 / 45 条别名写进 MySQL 8.0。

任务书里数据库写的是 MySQL 8.0，所以这里真建表真入库，向量索引按任务书说的
「本地持久化」——用 data/index/chunk_vectors.npy，不引入向量数据库。
"""
import json

import common

DDL = [
    """CREATE TABLE item (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(200) NOT NULL UNIQUE,
        dept VARCHAR(200),
        type VARCHAR(50),
        url VARCHAR(600),
        fetch_date DATE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE chunk (
        id INT AUTO_INCREMENT PRIMARY KEY,
        item_name VARCHAR(200) NOT NULL,
        kind VARCHAR(20) NOT NULL,
        text MEDIUMTEXT,
        url VARCHAR(600),
        dept VARCHAR(200),
        KEY idx_item (item_name)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    """CREATE TABLE alias (
        term VARCHAR(100) PRIMARY KEY,
        expansions VARCHAR(500)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    # 信息发布：公告
    """CREATE TABLE notice (
        id INT AUTO_INCREMENT PRIMARY KEY,
        title VARCHAR(300) NOT NULL,
        body TEXT,
        category VARCHAR(50),
        item_name VARCHAR(200),
        publisher VARCHAR(100),
        publish_time DATETIME,
        status VARCHAR(20) DEFAULT '已发布'
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    # 账号：管理员和导办员登录用，群众不登录
    """CREATE TABLE account (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) NOT NULL UNIQUE,
        password_hash VARCHAR(128) NOT NULL,
        role VARCHAR(20) DEFAULT '管理员'
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    # 导办员：待答复的问题（系统拒答时写入）
    """CREATE TABLE question (
        id INT AUTO_INCREMENT PRIMARY KEY,
        query VARCHAR(500) NOT NULL,
        guess_item VARCHAR(200),
        reason VARCHAR(300),
        status VARCHAR(20) DEFAULT '待答复',
        answer TEXT,
        answered_by VARCHAR(50),
        created_at DATETIME,
        answered_at DATETIME
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",

    # 问答记录：每次问答都记一条，供抽检和统计
    """CREATE TABLE qa_log (
        id INT AUTO_INCREMENT PRIMARY KEY,
        query VARCHAR(500),
        top_item VARCHAR(200),
        answer TEXT,
        refused TINYINT DEFAULT 0,
        checked_result VARCHAR(20),
        checked_by VARCHAR(50),
        created_at DATETIME
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]

DROPS = ["qa_log", "question", "notice", "account", "alias", "chunk", "item"]

# 预置账号：管理员管数据，导办员管质量，群众不登录
SEED_ACCOUNTS = [("admin", "123456", "管理员"), ("agent", "123456", "导办员")]


def reset_database():
    """重建验证用的库（只动 gov_guides 这个库，别的库不碰）。"""
    root = common.connect("mysql")
    with root.cursor() as cur:
        cur.execute("DROP DATABASE IF EXISTS %s" % common.DBNAME)
        cur.execute("CREATE DATABASE %s DEFAULT CHARSET utf8mb4" % common.DBNAME)
    root.close()

    conn = common.connect()
    with conn.cursor() as cur:
        for name in DROPS:
            cur.execute("DROP TABLE IF EXISTS %s" % name)
        for sql in DDL:
            cur.execute(sql)
    return conn


def load_all(conn):
    chunks = common.load_jsonl(common.CHUNKS)
    aliases = {k: v for k, v in
               json.load(open(common.ALIAS, encoding="utf-8")).items()
               if not k.startswith("_")}

    items, seen = [], set()
    for c in chunks:
        if c["item"] in seen:
            continue
        seen.add(c["item"])
        items.append((c["item"], c.get("dept", ""), c.get("type", ""),
                      c.get("url", ""), c.get("fetch_date", "2026-11-01")))

    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO item (name, dept, type, url, fetch_date) VALUES (%s,%s,%s,%s,%s)", items)
        cur.executemany(
            "INSERT INTO chunk (item_name, kind, text, url, dept) VALUES (%s,%s,%s,%s,%s)",
            [(c["item"], c["kind"], c["text"], c.get("url", ""), c.get("dept", "")) for c in chunks])
        cur.executemany(
            "INSERT INTO alias (term, expansions) VALUES (%s,%s)",
            [(k, json.dumps(v, ensure_ascii=False)) for k, v in aliases.items()])
        import auth
        cur.executemany(
            "INSERT INTO account (username, password_hash, role) VALUES (%s,%s,%s)",
            [(u, auth.hash_password(p), r) for u, p, r in SEED_ACCOUNTS])

    with conn.cursor() as cur:
        cur.execute("SELECT (SELECT COUNT(*) FROM item), (SELECT COUNT(*) FROM chunk), "
                    "(SELECT COUNT(*) FROM alias), (SELECT COUNT(*) FROM account)")
        n_items, n_chunks, n_alias, n_acc = cur.fetchone()
    return {"items": n_items, "chunks": n_chunks, "alias": n_alias, "accounts": n_acc}


def run(log):
    log("  重建数据库 %s（只动这个库）" % common.DBNAME)
    conn = reset_database()
    stat = load_all(conn)
    log("  入库：事项 %d 条 / 知识块 %d 条 / 别名 %d 条"
        % (stat["items"], stat["chunks"], stat["alias"]))
    with conn.cursor() as cur:
        cur.execute("SELECT kind, COUNT(*) FROM chunk GROUP BY kind ORDER BY COUNT(*) DESC")
        rows = cur.fetchall()
        cur.execute("SELECT name, dept, type FROM item LIMIT 2")
        sample = cur.fetchall()
    log("  切块分布：" + "，".join("%s %d" % (k, n) for k, n in rows))
    log("  抽查：" + "；".join("%s（%s，%s）" % (n, d, t) for n, d, t in sample))
    return conn, stat

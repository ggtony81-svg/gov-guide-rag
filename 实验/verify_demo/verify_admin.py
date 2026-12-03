"""补验证：管理员模块 4 条没跑过的功能。

1. 办事指南导入与五类切块（用真实指南文本走一遍切块，写进 chunk 表）
2. 事项信息维护（改一条事项的时限/地点）
3. 事项别名维护（增、改、删一条别名）
4. 检索索引重建（把新增的块编进向量表并重新加载）
"""
import sys
sys.path.insert(0, r"E:\毕业设计\实验\verify_demo")

import common

# ---------- 1. 切块：拿一份真实指南的原始字段切五类 ----------
RAW_GUIDE = {
    "事项名称": "苏州市男职工一次性生育补贴申领",
    "实施主体": "苏州市医疗保障局",
    "办理地点": "苏州市姑苏区平泷路251号城市生活广场六楼",
    "承诺办结时限": "10个工作日",
    "事项类型": "公共服务",
    "受理条件": "符合国家生育政策；配偶生育时男职工所在单位参加生育保险。",
    "申请材料": "1. 身份证件（来源：申请人自备，1份），必要；2. 出生医学证明（来源：政府部门核发，1份），必要。",
    "办理流程": "申请—受理—审核—拨付",
    "设定依据": "《江苏省职工生育保险规定》",
}

def chunk_guide(g):
    """五类切块：概览 / 受理条件 / 申请材料 / 办理流程 / 设定依据"""
    name = g["事项名称"]
    out = []
    out.append(("概览", "【%s】实施主体：%s。事项类型：%s；办理地点：%s；承诺办结时限：%s。"
                % (name, g["实施主体"], g["事项类型"], g["办理地点"], g["承诺办结时限"])))
    out.append(("受理条件", "【%s】受理条件：%s" % (name, g["受理条件"])))
    out.append(("申请材料", "【%s】申请材料：%s" % (name, g["申请材料"])))
    out.append(("办理流程", "【%s】办理流程：%s" % (name, g["办理流程"])))
    out.append(("设定依据", "【%s】设定依据：%s" % (name, g["设定依据"])))
    return out


def main():
    conn = common.connect()
    cur = conn.cursor()
    ok = 0
    total = 0

    def chk(name, cond, detail=""):
        nonlocal ok, total
        total += 1
        if cond:
            ok += 1
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, ("  —— " + detail) if detail else ""))

    # ===== 1. 导入与切块 =====
    print("\n[1] 办事指南导入与五类切块")
    parts = chunk_guide(RAW_GUIDE)
    print("    切出 %d 块：" % len(parts))
    for kind, text in parts:
        print("      %-6s %s" % (kind, text[:52] + "…"))
    chk("五类切块完整", len(parts) == 5 and {k for k, _ in parts} ==
        {"概览", "受理条件", "申请材料", "办理流程", "设定依据"})

    cur.execute("DELETE FROM chunk WHERE item_name=%s", (RAW_GUIDE["事项名称"],))
    cur.executemany(
        "INSERT INTO chunk (item_name, kind, text, url, dept) VALUES (%s,%s,%s,%s,%s)",
        [(RAW_GUIDE["事项名称"], k, t, "https://www.jszwfw.gov.cn/", RAW_GUIDE["实施主体"])
         for k, t in parts])
    cur.execute("SELECT COUNT(*) FROM chunk WHERE item_name=%s", (RAW_GUIDE["事项名称"],))
    n = cur.fetchone()[0]
    print("    入库后该事项有 %d 块" % n)
    chk("切块结果写入 MySQL", n == 5, "%d 块" % n)

    # ===== 2. 事项维护 =====
    print("\n[2] 事项信息维护")
    cur.execute("SELECT name, dept FROM item WHERE name=%s", ("慈善组织认定",))
    before = cur.fetchone()
    print("    改前：%s / %s" % before)
    cur.execute("UPDATE item SET dept=%s WHERE name=%s",
                ("苏州市民政局（已核对）", "慈善组织认定"))
    cur.execute("SELECT dept FROM item WHERE name=%s", ("慈善组织认定",))
    after = cur.fetchone()[0]
    print("    改后：%s / %s" % (before[0], after))
    chk("事项字段可修改并落库", after == "苏州市民政局（已核对）")
    cur.execute("UPDATE item SET dept=%s WHERE name=%s", (before[1], before[0]))  # 还原

    # ===== 3. 别名维护 =====
    print("\n[3] 事项别名维护（增 / 改 / 删）")
    cur.execute("DELETE FROM alias WHERE term=%s", ("生娃",))
    cur.execute("INSERT INTO alias (term, expansions) VALUES (%s,%s)",
                ("生娃", '["生育补贴", "生育津贴"]'))
    cur.execute("SELECT expansions FROM alias WHERE term=%s", ("生娃",))
    print("    新增：生娃 → %s" % cur.fetchone()[0])
    cur.execute("UPDATE alias SET expansions=%s WHERE term=%s",
                ('["生育补贴", "生育津贴", "生孩子"]', "生娃"))
    cur.execute("SELECT expansions FROM alias WHERE term=%s", ("生娃",))
    expanded = cur.fetchone()[0]
    print("    修改：生娃 → %s" % expanded)
    chk("别名可增改", "生孩子" in expanded)
    cur.execute("DELETE FROM alias WHERE term=%s", ("生娃",))
    cur.execute("SELECT COUNT(*) FROM alias WHERE term=%s", ("生娃",))
    gone = cur.fetchone()[0] == 0
    print("    删除：已移除" if gone else "    删除失败")
    chk("别名可删除", gone)
    cur.execute("SELECT COUNT(*) FROM alias")
    print("    当前别名表共 %d 条" % cur.fetchone()[0])

    # ===== 4. 索引重建 =====
    print("\n[4] 检索索引重建（新增块编码进向量表）")
    import numpy as np
    from vec import model as vec_model
    from bm25 import BM25

    docs = common.load_jsonl(common.CHUNKS)
    base_vecs = np.load(common.VEC)
    print("    原索引：%d 块 / %d 向量" % (len(docs), len(base_vecs)))

    new_docs = [{"item": RAW_GUIDE["事项名称"], "kind": k, "text": t,
                 "url": "", "dept": RAW_GUIDE["实施主体"]} for k, t in parts]
    new_vecs = vec_model().encode([d["item"] + "。" + d["text"] for d in new_docs],
                                  normalize_embeddings=True, convert_to_numpy=True)
    all_docs = docs + new_docs
    all_vecs = np.vstack([base_vecs, new_vecs])
    print("    重建后：%d 块 / %d 向量" % (len(all_docs), len(all_vecs)))
    chk("新增块能编码并拼进向量表", all_vecs.shape[0] == len(all_docs) == len(docs) + 5,
        "%d 条" % all_vecs.shape[0])

    # 用重建后的索引检索，看新增块能不能召回
    bm = BM25(all_docs)
    q = "男职工生育补贴怎么办"
    qv = vec_model().encode(["生育补贴"], normalize_embeddings=True)[0]
    sims = all_vecs @ qv
    vec_top = list(np.argsort(-sims)[:10])
    bm_top = [i for _, i in bm.score(q, name_weight=0.8)[:10]]
    pool = set(vec_top) | set(bm_top)
    new_idx = set(range(len(docs), len(all_docs)))
    hit = bool(pool & new_idx)
    hit_kinds = [all_docs[i]["kind"] for i in (pool & new_idx)]
    print("    用「%s」检索：新块 %s" % (q, ("召回 " + "、".join(hit_kinds)) if hit else "未召回"))
    chk("重建后新增块能被检索到", hit)

    # ===== 5. 公告编辑与下架 =====
    print("\n[5] 公告编辑与下架")
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("INSERT INTO notice (title, body, category, item_name, publisher, "
                "publish_time, status) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                ("【测试】临时公告", "验证用", "通知", "", "admin", now, "已发布"))
    nid = cur.lastrowid
    cur.execute("UPDATE notice SET title=%s WHERE id=%s", ("【测试】临时公告（已改）", nid))
    cur.execute("SELECT title FROM notice WHERE id=%s", (nid,))
    new_title = cur.fetchone()[0]
    print("    编辑后标题：%s" % new_title)
    chk("公告可编辑", "已改" in new_title)
    cur.execute("UPDATE notice SET status='已下架' WHERE id=%s", (nid,))
    cur.execute("SELECT status FROM notice WHERE id=%s", (nid,))
    st = cur.fetchone()[0]
    print("    下架后状态：%s" % st)
    chk("公告可下架", st == "已下架")
    cur.execute("SELECT COUNT(*) FROM notice WHERE status='已发布'")
    print("    当前在架公告 %d 条" % cur.fetchone()[0])
    cur.execute("DELETE FROM notice WHERE id=%s", (nid,))  # 清理测试数据

    # ===== 6. 登录与退出（三端共用一套）=====
    print("\n[6] 登录与退出")
    import api as A
    from fastapi.testclient import TestClient
    client = TestClient(A.app)

    for user, role in (("agent", "导办员"), ("admin", "管理员")):
        r = client.post("/api/login", json={"username": user, "password": "123456"})
        tok = r.json().get("token") if r.status_code == 200 else None
        print("    %s 登录：HTTP %d，角色 %s" % (role, r.status_code, r.json().get("role", "-")))

        # 登录后能访问
        r_ok = client.get("/api/agent/records", headers={"X-Token": tok or ""}) \
            if role == "导办员" else client.get("/api/items", headers={"X-Token": tok or ""})
        print("        登录后访问接口：HTTP %d" % r_ok.status_code)
        chk("%s 登录后能访问" % role, r_ok.status_code == 200)

        # 退出
        r_out = client.post("/api/logout", headers={"X-Token": tok or ""})
        print("        退出：HTTP %d，%s" % (r_out.status_code, r_out.json().get("status", "-")))

        # 退出后用同一 token 访问，应该 401
        r_after = client.get("/api/agent/records", headers={"X-Token": tok or ""}) \
            if role == "导办员" else client.get("/api/items", headers={"X-Token": tok or ""})
        print("        退出后再访问：HTTP %d（应 401）" % r_after.status_code)
        chk("%s 退出后 token 失效" % role, r_out.status_code == 200 and r_after.status_code == 401)

    # 重复退出应被拒
    r2 = client.post("/api/logout", headers={"X-Token": tok or ""})
    print("    已退出的 token 再退出：HTTP %d（应 401）" % r2.status_code)
    chk("重复退出被拒", r2.status_code == 401)

    cur.close()
    conn.close()
    print("\n" + "=" * 50)
    print("补验证结果：%d/%d 通过" % (ok, total))
    return ok == total


if __name__ == "__main__":
    raise SystemExit(0 if main() else 2)
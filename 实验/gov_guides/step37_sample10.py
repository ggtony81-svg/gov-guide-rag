"""抽样 10 个苏州高频事项，抓详情并抽取字段，验证端到端可用性。"""
import json
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
s = requests.Session()
s.headers.update(UA)

rows = [json.loads(l) for l in open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou.jsonl", encoding="utf-8")]


def pick(pat, n):
    return [r for r in rows if re.search(pat, r["dept_name"] or "")][:n]


targets = pick("人力资源|社会保障", 4) + pick("医疗保障", 3) + pick("公积金", 3)


def text_of(html):
    t = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&")
    return re.sub(r"[ \t]+", " ", t)


def field(txt, label, nexts, maxlen=400):
    pat = label + r"[:：]?\s*(.{0,%d}?)(?:" % maxlen + "|".join(nexts) + ")"
    m = re.search(pat, txt, re.S)
    if not m or m.group(1) is None:
        return ""
    return re.sub(r"\s+", " ", m.group(1)).strip()


out = []
for it in targets:
    url = f"{BASE}/jszwfw/bscx/itemlist/bszn.do?webId=3&iddept_ql_inf={it['task_code']}&ql_kind=07"
    try:
        r = s.get(url, timeout=25)
        r.encoding = r.apparent_encoding or "utf-8"
        txt = text_of(r.text)
        cond = field(txt, "受理条件", ["办理材料", "申请材料", "办理流程"])
        mats = field(txt, "办理材料|申请材料", ["办理流程", "法定办结", "承诺办结"], 800)
        legal = field(txt, "法定办结时限", ["承诺办结", "办理地点"], 60)
        promise = field(txt, "承诺办结时限", ["办理地点", "办理时间", "咨询方式"], 60)
        place = field(txt, "办理地点", ["办理时间", "咨询方式", "办理形式"], 150)
        tel = field(txt, "咨询方式|咨询电话", ["办理形式", "监督投诉", "收费情况"], 80)
        out.append({
            "task_name": it["task_name"], "dept": it["dept_name"], "url": url,
            "cond_len": len(cond), "mat_len": len(mats), "legal": legal,
            "promise": promise, "place": place[:60], "tel": tel[:50],
        })
        print(f"{it['task_name'][:26]:26s} 条件{len(cond):3d} 材料{len(mats):3d} 法定{legal[:8]:8s} 承诺{promise[:8]:8s} 地点{'有' if place else '无'} 电话{'有' if tel else '无'}")
    except Exception as e:
        print("ERR", it["task_name"], type(e).__name__)
    time.sleep(0.6)

with open(r"E:\毕业设计\data\gov_guides\jiangsu_suzhou_sample10.jsonl", "w", encoding="utf-8") as fp:
    for o in out:
        fp.write(json.dumps(o, ensure_ascii=False) + "\n")
print("\n样例落盘:", len(out))
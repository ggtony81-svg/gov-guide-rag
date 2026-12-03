"""全国 31 个省级政务服务网体检：robots 是否放行、首页是否服务端渲染。"""
import re
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
SITES = {
    "北京": "https://banshi.beijing.gov.cn",
    "天津": "https://zwfw.tj.gov.cn",
    "河北": "http://www.hbzwfw.gov.cn",
    "山西": "http://zwfw.shanxi.gov.cn",
    "内蒙古": "https://zwfw.nmg.gov.cn",
    "辽宁": "https://zwfw.ln.gov.cn",
    "吉林": "https://zwfw.jl.gov.cn",
    "黑龙江": "https://zwfw.hlj.gov.cn",
    "上海": "https://zwdt.sh.gov.cn",
    "江苏": "https://www.jszwfw.gov.cn",
    "浙江": "https://www.zjzwfw.gov.cn",
    "安徽": "https://www.ahzwfw.gov.cn",
    "福建": "https://zwfw.fujian.gov.cn",
    "江西": "http://www.jxzwfww.gov.cn",
    "山东": "http://www.sdzwfw.gov.cn",
    "河南": "https://www.hnzwfw.gov.cn",
    "湖北": "http://zwfw.hubei.gov.cn",
    "湖南": "https://zwfw-new.hunan.gov.cn",
    "广东": "https://www.gdzwfw.gov.cn",
    "广西": "http://zwfw.gxzf.gov.cn",
    "海南": "https://wssp.hainan.gov.cn",
    "重庆": "http://zwfw.cq.gov.cn",
    "四川": "https://www.sczwfw.gov.cn",
    "贵州": "https://zwfw.guizhou.gov.cn",
    "云南": "https://www.ynzwfw.gov.cn",
    "西藏": "https://zwfw.xizang.gov.cn",
    "陕西": "http://www.sxzwfw.gov.cn",
    "甘肃": "https://zwfw.gansu.gov.cn",
    "青海": "http://zwfw.qinghai.gov.cn",
    "宁夏": "https://zwfw.nx.gov.cn",
    "新疆": "https://zwfw.xinjiang.gov.cn",
}

ZH = re.compile(r"[\u4e00-\u9fa5]")

print("省份 | robots | 首页 | 中文字数 | 办事指南 | 判断")
for name, base in SITES.items():
    rb, home, zh, guide, verdict = "-", "-", 0, 0, ""
    s = requests.Session()
    s.headers.update(UA)
    try:
        r = s.get(base + "/robots.txt", timeout=10, allow_redirects=False)
        if r.status_code == 200 and ("Disallow" in r.text or "User-agent" in r.text):
            txt = r.text
            dis = re.findall(r"Disallow:\s*(\S+)", txt)
            rb = "限制" if dis else "放行"
        elif r.status_code in (301, 302):
            rb = "302→无"
        elif r.status_code == 404:
            rb = "无"
        else:
            rb = str(r.status_code)
    except Exception:
        rb = "ERR"
    try:
        r = s.get(base + "/", timeout=15)
        r.encoding = r.apparent_encoding or "utf-8"
        t = r.text
        zh = len(ZH.findall(t))
        guide = t.count("办事指南")
        verdict = "SPA" if zh < 800 else ("SSR" if guide else "SSR?")
        home = str(r.status_code)
    except Exception as e:
        home = "ERR"
        verdict = type(e).__name__[:10]
    print(f"{name} | {rb} | {home} | {zh} | {guide} | {verdict}")
    time.sleep(0.8)
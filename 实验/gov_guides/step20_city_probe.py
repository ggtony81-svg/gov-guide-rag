"""批量体检候选城市站点：robots.txt 是否放行、首页是否可达。"""
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}

# 候选：省级政务服务网 + 地市政务服务网 + 开放数据平台
TARGETS = {
    "浙江政务服务网": "https://www.zjzwfw.gov.cn",
    "上海一网通办": "https://zwdt.sh.gov.cn",
    "广东政务服务网": "https://www.gdzwfw.gov.cn",
    "江苏政务服务网": "https://www.jszwfw.gov.cn",
    "山东政务服务网": "https://www.sdzwfw.gov.cn",
    "四川政务服务网": "https://www.sczwfw.gov.cn",
    "湖北政务服务网": "http://zwfw.hubei.gov.cn",
    "河南政务服务网": "https://www.hnzwfw.gov.cn",
    "浙江数据开放": "https://data.zjzwfw.gov.cn",
    "上海公共数据开放": "https://data.sh.gov.cn",
    "深圳开放数据": "https://opendata.sz.gov.cn",
    "广州开放数据": "http://data.gz.gov.cn",
    "山东公共数据开放": "http://data.sd.gov.cn",
    "北京开放数据": "https://data.beijing.gov.cn",
}

out = []
for name, base in TARGETS.items():
    rec = {"name": name, "base": base}
    for path in ("/robots.txt", "/"):
        try:
            r = requests.get(base + path, headers=UA, timeout=12, allow_redirects=True)
            body = r.text[:300].replace("\n", " ") if path == "/robots.txt" else ""
            rec[path] = (r.status_code, body)
        except Exception as e:
            rec[path] = ("ERR", f"{type(e).__name__}: {str(e)[:60]}")
        time.sleep(0.3)
    out.append(rec)
    print(f"{name:<10} robots={rec['/robots.txt']}")
    print(f"{'':<10} home={rec['/']}")
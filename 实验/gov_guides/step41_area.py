"""测江苏平台能不能按区县筛事项（户口/身份证这类基层事项在区县）。"""
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}
BASE = "https://www.jszwfw.gov.cn"
API = BASE + "/jszwfw/bscx/itemlist/grshowtype.do"
s = requests.Session()
s.headers.update(UA)
H = {"X-Requested-With": "XMLHttpRequest", "Referer": BASE + "/"}


def q(**kw):
    data = {"webId": "3", "themid": "", "deptid": "", "word": "", "pageno": "1", "pagesize": "13"}
    data.update({k: str(v) for k, v in kw.items()})
    r = s.post(API, data=data, timeout=25, headers=H)
    j = r.json().get("params", {})
    return j.get("listcount"), j.get("list", [])[:2]


for param in ("areaCode", "areacode", "xzqh", "zone", "area"):
    for code in ("320505", "320506"):
        try:
            n, items = q(**{param: code})
            names = [i.get("task_name") for i in items]
            print(f"{param}={code}: listcount={n} 示例={names}")
        except Exception as e:
            print(f"{param}={code}: ERR {type(e).__name__}")
print("基线 webId=3:", q()[0])
"""临时探针：带 UA 抓页面，看状态码和首段内容。"""
import sys
import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def get(url, **kw):
    r = requests.get(url, headers={"User-Agent": UA}, timeout=20, **kw)
    r.encoding = r.apparent_encoding or "utf-8"
    return r


if __name__ == "__main__":
    for url in sys.argv[1:]:
        try:
            r = get(url)
            print(f"--- {url}\nstatus={r.status_code} ctype={r.headers.get('Content-Type')} len={len(r.content)}")
            if "html" in (r.headers.get("Content-Type") or "") or url.endswith(".html"):
                print(r.text[:600].replace("\n", " ")[:600])
        except Exception as e:
            print(f"--- {url}\nERR {type(e).__name__}: {e}")
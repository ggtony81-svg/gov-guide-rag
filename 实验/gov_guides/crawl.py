"""通用抓取小工具：UA、cookie、编码、识别浏览器校验页。"""
import re
import time

import requests

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

CHALLENGE_MARKS = ("rtcsetcookie", "getIPs", "云防护", "flash.js", "checkflash")


class Fetcher:
    def __init__(self, delay=1.0):
        self.s = requests.Session()
        self.s.headers.update(UA)
        self.delay = delay
        self._last = 0.0

    def get(self, url, referer=None, timeout=20, binary=False):
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        headers = {"Referer": referer} if referer else {}
        r = self.s.get(url, headers=headers, timeout=timeout, allow_redirects=True)
        if binary:
            return r
        r.encoding = _pick_encoding(r)
        return r

    def text(self, url, **kw):
        return self.get(url, **kw).text

    def post(self, url, data, referer=None, timeout=25):
        wait = self.delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        headers = {"Referer": referer} if referer else {}
        r = self.s.post(url, data=data, headers=headers, timeout=timeout)
        r.encoding = _pick_encoding(r)
        return r


def _pick_encoding(r):
    declared = (r.headers.get("Content-Type") or "").lower()
    m = re.search(r"charset=([\w-]+)", declared)
    if m:
        enc = m.group(1).lower()
        return "gb18030" if enc in ("gb2312", "gbk", "gb18030") else enc
    body = r.content[:4096].lower()
    if b'charset="utf-8"' in body or b"charset=utf-8" in body or b"charset='utf-8'" in body:
        return "utf-8"
    if b"gb2312" in body or b"gbk" in body:
        return "gb18030"
    return r.apparent_encoding or "utf-8"


def is_challenge(html):
    return any(mark in html for mark in CHALLENGE_MARKS)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s).strip()


def abs_url(base, href):
    from urllib.parse import urljoin

    return urljoin(base, href)
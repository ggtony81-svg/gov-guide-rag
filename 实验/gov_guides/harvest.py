"""采集区县政府站上的办事指南。

用法：
    python harvest.py nanhe            # 采南和区
    python harvest.py --stats          # 只统计已有数据

产出：
    data/gov_guides/<district>/html/*.html      原始文章页
    data/gov_guides/<district>/file/*           下载的附件
    data/gov_guides/<district>/manifest.jsonl   每篇文章一行
"""
import json
import os
import re
import sys
import time
from datetime import date

from crawl import Fetcher, abs_url, is_challenge, strip_tags

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "data", "gov_guides")
TODAY = date.today().isoformat()

SITES = {
    "nanhe": {
        "name": "南和区",
        "base": "http://info.nanhe.gov.cn",
        "search": "/search.jsp?pn={pn}&keywords={kw}",
        "keywords": ["办事指南", "一件事", "一次办", "进驻事项", "事项清单", "权力清单", "服务指南"],
        "max_pages": 8,
    },
}


def dbl(s):
    from urllib.parse import quote

    return quote(quote(s, safe=""), safe="")


def get_ok(f, url, tries=4, referer=None):
    for _ in range(tries):
        try:
            r = f.get(url, referer=referer)
            if not is_challenge(r.text):
                return r
        except Exception:
            pass
        time.sleep(2)
    return None


def search_articles(f, site, keyword):
    """翻搜索页，收集 (url, title)。"""
    found, seen = [], set()
    for pn in range(1, site["max_pages"] + 1):
        url = site["base"] + site["search"].format(pn=pn, kw=dbl(keyword))
        r = get_ok(f, url, referer=site["base"] + "/index.html")
        if r is None:
            break
        t = r.text
        hits = re.findall(r'href="(/content/[^"]+)"[^>]*title="([^"]*)"', t)
        if not hits:
            hits = [
                (h, strip_tags(x))
                for h, x in re.findall(r'href="(/content/[^"]+)"[^>]*>(.{0,90}?)</a>', t, re.S)
            ]
        new = 0
        for h, title in hits:
            u = abs_url(site["base"], h)
            if u in seen:
                continue
            seen.add(u)
            found.append((u, title.strip()))
            new += 1
        m = re.search(r"<i[^>]*>\s*\d+\s*</i>\s*/\s*(\d+)", t)
        total_pages = int(m.group(1)) if m else 1
        if new == 0 or pn >= total_pages:
            break
    return found


def fetch_article(f, site, url, title_hint):
    r = get_ok(f, url, referer=site["base"] + "/index.html")
    if r is None:
        return None
    t = r.text
    title = title_hint
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    if m:
        title = strip_tags(m.group(1))
    body = re.sub(r"<script.*?</script>", " ", t, flags=re.S)
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    text = re.sub(r"\s+", " ", strip_tags(body))

    published = ""
    m = re.search(r"发布时间：\s*(\d{4}-\d{2}-\d{2})", t)
    if m:
        published = m.group(1)
    dept = ""
    m = re.search(r"发布机构：\s*([^\s<]{1,30})", re.sub(r"<[^>]+>", " ", t))
    if m:
        dept = m.group(1)

    atts = re.findall(r'href="([^"]+?\.(?:pdf|doc|docx|xls|xlsx))"', t)
    atts = [abs_url(url, a) for a in atts]
    atts = [a for a in dict.fromkeys(atts) if "/main/file/" in a]

    return {
        "url": url,
        "title": title,
        "published": published,
        "department": dept,
        "text": text,
        "attachments": atts,
    }


def download(f, url, dest_dir):
    ext = os.path.splitext(url)[1].lower()
    name = re.sub(r"[^\w.-]", "_", url.rstrip("/").split("/")[-1])
    if not name.lower().endswith(ext):
        name += ext
    path = os.path.join(dest_dir, name)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    try:
        r = f.get(url, binary=True, timeout=40)
        if r.status_code == 200 and r.content[:4] in (b"%PDF", b"\xd0\xcf\x11\xe0") or r.content[:2] == b"PK":
            with open(path, "wb") as fp:
                fp.write(r.content)
            return path
    except Exception as e:
        print("   ! download fail", url, e)
    return None


def run(district):
    site = SITES[district]
    base_dir = os.path.join(OUT, district)
    html_dir = os.path.join(base_dir, "html")
    file_dir = os.path.join(base_dir, "file")
    os.makedirs(html_dir, exist_ok=True)
    os.makedirs(file_dir, exist_ok=True)

    f = Fetcher(delay=1.2)
    seen = set()
    records = []

    for kw in site["keywords"]:
        arts = search_articles(f, site, kw)
        print(f"[{kw}] {len(arts)} articles")
        for url, title in arts:
            if url in seen:
                continue
            seen.add(url)
            info = fetch_article(f, site, url, title)
            if info is None:
                print("   ! fetch fail", url)
                continue
            # 只留跟办事指南/清单相关的
            if not re.search(r"指南|清单|一件事|一次办|事项", info["title"] + info["text"][:200]):
                continue
            local_files = []
            for a in info["attachments"]:
                p = download(f, a, file_dir)
                local_files.append({"url": a, "path": os.path.relpath(p, ROOT) if p else None})
            rec = {
                "district": site["name"],
                "url": url,
                "title": info["title"],
                "published": info["published"],
                "department": info["department"],
                "fetched_at": TODAY,
                "attachments": local_files,
                "text": info["text"],
            }
            records.append(rec)
            print(f"   + {info['title'][:40]} | att={len(local_files)}")

    with open(os.path.join(base_dir, "manifest.jsonl"), "w", encoding="utf-8") as fp:
        for r in records:
            fp.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\n共 {len(records)} 篇，附件 {sum(len(r['attachments']) for r in records)} 个")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "--stats":
        run(sys.argv[1])
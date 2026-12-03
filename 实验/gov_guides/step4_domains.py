"""试探邢台各区县政府站点域名是否可达。"""
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0 Safari/537.36"}

candidates = {
    "襄都区": ["xiangdu.gov.cn", "www.xiangdu.gov.cn", "xtxiangdu.gov.cn"],
    "信都区": ["xindu.gov.cn", "www.xindu.gov.cn", "xtxindu.gov.cn"],
    "任泽区": ["www.renze.gov.cn", "renze.gov.cn"],
    "南和区": ["www.nanhe.gov.cn", "nanhe.gov.cn", "info.nanhe.gov.cn"],
    "沙河市": ["www.shahe.gov.cn", "shahe.gov.cn"],
    "南宫市": ["www.nangong.gov.cn", "nangong.gov.cn"],
    "临城县": ["www.lincheng.gov.cn", "lincheng.gov.cn"],
    "内丘县": ["www.neiqiu.gov.cn", "neiqiu.gov.cn"],
    "柏乡县": ["www.baixiang.gov.cn", "baixiang.gov.cn"],
    "隆尧县": ["www.longyao.gov.cn", "longyao.gov.cn"],
    "宁晋县": ["www.ningjin.gov.cn", "ningjin.gov.cn"],
    "巨鹿县": ["www.julu.gov.cn", "julu.gov.cn"],
    "平乡县": ["www.pingxiang.gov.cn", "pingxiang.gov.cn"],
    "新河县": ["www.xinhe.gov.cn", "xinhe.gov.cn"],
    "广宗县": ["www.guangzong.gov.cn", "guangzong.gov.cn"],
    "威县": ["www.weixian.gov.cn", "weixian.gov.cn"],
    "清河县": ["www.qinghe.gov.cn", "qinghe.gov.cn"],
    "临西县": ["www.linxi.gov.cn", "linxi.gov.cn"],
}

for name, hosts in candidates.items():
    for h in hosts:
        url = f"http://{h}/"
        try:
            r = requests.get(url, headers=UA, timeout=8, allow_redirects=True)
            r.encoding = r.apparent_encoding or "utf-8"
            title = ""
            if "<title>" in r.text:
                title = r.text.split("<title>")[1].split("</title>")[0].strip()
            print(f"{name}\t{h}\tOK {r.status_code}\t{title[:30]}\tfinal={r.url[:60]}")
        except Exception as e:
            print(f"{name}\t{h}\tERR\t{type(e).__name__}: {str(e)[:60]}")
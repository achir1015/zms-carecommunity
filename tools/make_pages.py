"""產生線上版（GitHub Pages）：web/ → docs/

- 管理畫面多載入 js/local.js：API 交給背景執行緒的 Pyodide，跑和電腦版同一份 lcc 套件（資料庫換成 SQLite，
  存在瀏覽器的 IndexedDB）。
- docs/py/：lcc/*.py 與內建題庫 assets/seed/exam.json.gz，files.json 列出要載入的檔案。
- PWA：manifest.webmanifest、sw.js（改版時快取名稱跟著版本與內容雜湊改變）。

用法：python tools/make_pages.py
"""
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from lcc import APP_NAME, APP_VERSION  # noqa: E402

WEB = os.path.join(HERE, "web")
OUT = os.path.join(HERE, "docs")
SKIP = shutil.ignore_patterns("manifest.json", "__pycache__", "test-*.html")


def main():
    keep = {"ios"}                                   # docs/ios 安裝頁另外維護，不要刪
    if os.path.isdir(OUT):
        for n in os.listdir(OUT):
            if n in keep:
                continue
            p = os.path.join(OUT, n)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(OUT, exist_ok=True)
    for n in os.listdir(WEB):
        s, d = os.path.join(WEB, n), os.path.join(OUT, n)
        if os.path.isdir(s):
            shutil.copytree(s, d, ignore=SKIP)
        else:
            shutil.copy2(s, d)

    # Python 程式與題庫
    files = []
    for n in sorted(os.listdir(os.path.join(HERE, "lcc"))):
        if n.endswith(".py"):
            files.append("lcc/" + n)
    files.append("assets/seed/exam.json.gz")
    for f in files:
        d = os.path.join(OUT, "py", f)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(os.path.join(HERE, f), d)
    json.dump(files, open(os.path.join(OUT, "py", "files.json"), "w", encoding="utf-8"))

    # 管理畫面
    p = os.path.join(OUT, "index.html")
    html = open(p, encoding="utf-8").read()
    html = html.replace('<script src="js/api.js"></script>',
                        '<script>window.BF_WEB_VERSION = %s;</script>\n<script src="js/api.js"></script>\n'
                        '<script src="js/local.js"></script>' % json.dumps(APP_VERSION), 1)
    head = ('<link rel="manifest" href="manifest.webmanifest">\n'
            '<meta name="theme-color" content="#2e8b57">\n'
            '<meta name="apple-mobile-web-app-capable" content="yes">\n'
            '<meta name="mobile-web-app-capable" content="yes">\n'
            '<meta name="description" content="長照學園 LINE 群組經營：群組 ID、發布訊息、AI 小幫手（單一級學科 887 題、'
            '實務經驗、長照輔具、人力需求），虛擬測試群組與真人語音教學；免安裝、資料存在這台裝置。">\n')
    title = "<title>%s</title>" % APP_NAME
    assert title in html, "index.html 的 <title> 改了，請更新 make_pages.py"
    html = html.replace(title, "<title>%s（線上版）</title>" % APP_NAME, 1)
    html = html.replace("</head>", head + "</head>", 1)
    html = html.replace('<p id="splash-msg">啟動中，正在準備資料庫…</p>',
                        '<p id="splash-msg">正在啟動線上版…</p>', 1)
    html = html.replace("<script>BF.boot();</script>",
                        "<script>BF.boot();\nif ('serviceWorker' in navigator && location.protocol === 'https:' && !window.ZMSIOS && !window.ZMSAndroid)"
                        " navigator.serviceWorker.register('sw.js');</script>", 1)
    assert "js/local.js" in html and "sw.js" in html, "index.html 結構改了，請更新 make_pages.py"
    open(p, "w", encoding="utf-8", newline="\n").write(html)

    json.dump({"name": APP_NAME, "short_name": "長照社群", "start_url": "./", "scope": "./", "display": "standalone",
               "background_color": "#eef6f0", "theme_color": "#2e8b57", "lang": "zh-TW",
               "icons": [{"src": "assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
                         {"src": "assets/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"}]},
              open(os.path.join(OUT, "manifest.webmanifest"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # Service worker：程式檔 network-first（有網路就拿最新）、其他（圖示、語音、題庫）cache-first
    h = hashlib.sha1()
    for root, _, fs in os.walk(OUT):
        if os.sep + "ios" in root:
            continue
        for f in sorted(fs):
            if f.endswith((".js", ".css", ".html", ".py", ".json")):
                h.update(open(os.path.join(root, f), "rb").read())
    cache = "zms-carecommunity-%s-%s" % (APP_VERSION, h.hexdigest()[:8])
    sw = """const CACHE = %s;
self.addEventListener('install', (e) => { self.skipWaiting(); e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['./', 'index.html']))); });
self.addEventListener('activate', (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.includes('/ios/')) return;
  const code = /\\.(html|js|css|webmanifest|py|json)$|\\/$/.test(u.pathname);
  e.respondWith(code
    ? fetch(e.request).then((r) => { const c = r.clone(); caches.open(CACHE).then((x) => x.put(e.request, c)); return r; }).catch(() => caches.match(e.request, { ignoreSearch: true }))
    : caches.match(e.request).then((m) => m || fetch(e.request).then((r) => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then((x) => x.put(e.request, c)); } return r; })));
});
""" % json.dumps(cache)
    open(os.path.join(OUT, "sw.js"), "w", encoding="utf-8", newline="\n").write(sw)
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    print("docs/ 完成", cache, "（Python 檔 %d 個）" % len(files))


if __name__ == "__main__":
    main()

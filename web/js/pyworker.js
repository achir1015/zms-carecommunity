/* 線上版的「後端」：在背景執行緒載入 Pyodide（WebAssembly 版 Python），執行和電腦版同一份 lcc 套件。
 * 資料庫是 SQLite，檔案放在 /lcc（掛 IndexedDB），每次有寫入就同步回瀏覽器儲存空間。
 * Pyodide 314 以後只支援 module worker（local.js 用 { type: 'module' } 建立）。 */
// iPhone／iPad App 把 Pyodide 一起包進 App（web/pyodide/），不用網路；線上版從 CDN 下載
const CDN = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';
const LOCALPY = new URL('../pyodide/', import.meta.url).href;
const APP = '/home/pyodide/app';
let ready = null;
let py = null;
let chain = Promise.resolve();          // 一次只處理一個請求（SQLite 單一連線）

const sync = (populate) => new Promise((res, rej) => py.FS.syncfs(populate, (e) => (e ? rej(e) : res())));
const say = (msg) => self.postMessage({ progress: msg });

function boot() {
  if (!ready) {
    ready = (async () => {
      let pyBase = CDN;
      try { if ((await fetch(LOCALPY + 'pyodide.mjs', { method: 'HEAD' })).ok) pyBase = LOCALPY; } catch (e) { /* 用 CDN */ }
      say(pyBase === CDN ? '正在下載 Python 執行環境（第一次約 10 MB，之後會記住）…' : '正在啟動 Python 執行環境…');
      const { loadPyodide } = await import(pyBase + 'pyodide.mjs');
      py = await loadPyodide({ indexURL: pyBase });
      say('正在載入資料庫元件…');
      try { py.runPython('import sqlite3'); } catch (e) { await py.loadPackage('sqlite3'); }   // 新版已內建
      // 密碼雜湊要 OpenSSL 版 hashlib（pbkdf2_hmac）
      if (!py.runPython('import hashlib; hasattr(hashlib, "pbkdf2_hmac")')) {
        try { await py.loadPackage('hashlib'); py.runPython('import importlib, hashlib; importlib.reload(hashlib)'); } catch (e) { /* webrt 有純 Python 備援 */ }
      }
      const base = new URL('../py/', import.meta.url);
      const files = await (await fetch(new URL('files.json', base), { cache: 'no-cache' })).json();
      say('正在載入程式…');
      await Promise.all(files.map(async (f) => {
        const r = await fetch(new URL(f, base), { cache: 'no-cache' });
        if (!r.ok) throw new Error('下載失敗：' + f);
        const path = APP + '/' + f;
        py.FS.mkdirTree(path.slice(0, path.lastIndexOf('/')));
        py.FS.writeFile(path, new Uint8Array(await r.arrayBuffer()));
      }));
      py.FS.mkdirTree('/lcc');
      py.FS.mount(py.FS.filesystems.IDBFS, {}, '/lcc');
      await sync(true);
      say('正在準備資料庫（第一次會匯入 887 題學科題庫）…');
      py.runPython(`import sys\nsys.path.insert(0, "${APP}")\nfrom lcc import webrt\nwebrt.boot()`);
      await sync(false);
      return py;
    })();
    ready.catch(() => { ready = null; });
  }
  return ready;
}

async function handle({ id, name, params, sid }) {
  try {
    await boot();
    const fn = py.globals.get('webrt').call;
    const out = JSON.parse(fn(name, JSON.stringify(params || {}), sid || ''));
    if (out.dirty) await sync(false);
    self.postMessage({ id, res: out });
  } catch (err) {
    self.postMessage({ id, res: { ok: false, status: 503, error: '線上版啟動失敗：' + String((err && err.message) || err).slice(0, 300) } });
  }
}

self.onmessage = (e) => {
  if (e.data && e.data.boot) { boot().then(() => self.postMessage({ booted: true }), (err) => self.postMessage({ bootError: String((err && err.message) || err) })); return; }
  chain = chain.then(() => handle(e.data));
};

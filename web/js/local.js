/* 線上版：把 BF.api／BF.get 交給背景執行緒裡的 Python（pyworker.js），不需要伺服器。
 * 只有 tools/make_pages.py 產生的 docs/ 會載入這個檔案；電腦版不會。 */
(function () {
  const BF = window.BF;
  BF.WEB = true;
  const worker = new Worker('js/pyworker.js', { type: 'module' });
  const wait = new Map();
  let seq = 0;
  worker.onmessage = (e) => {
    const d = e.data || {};
    if (d.progress) { const m = document.getElementById('splash-msg'); if (m) m.textContent = d.progress; return; }
    if (d.bootError) { const m = document.getElementById('splash-msg'); if (m) m.textContent = '啟動失敗：' + d.bootError + '（請確認網路後重新整理）'; return; }
    const w = wait.get(d.id);
    if (!w) return;
    wait.delete(d.id);
    const r = d.res || {};
    if (r.ok) return w.res(r.data);
    if (r.status === 401 && BF.onLoggedOut) BF.onLoggedOut();
    const err = new Error(r.error || '錯誤');
    err.status = r.status;
    w.rej(err);
  };
  worker.postMessage({ boot: true });
  BF.LOCAL = {
    call(name, params) {
      return new Promise((res, rej) => {
        const id = ++seq;
        wait.set(id, { res, rej });
        worker.postMessage({ id, name, params: params || {}, sid: BF.sid });
      });
    },
  };
})();

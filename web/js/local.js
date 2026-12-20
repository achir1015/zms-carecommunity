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
  // iPhone／iPad App（ios/）：同一份網頁＋App 內建 Pyodide；更新檢查看安裝頁的 manifest.plist
  const IOSB = window.ZMSIOS && window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.zms;
  BF.IOS = !!IOSB;
  // Android App（android/）：同一份網頁＋APK 內建 Pyodide；更新檢查看 GitHub 最新發佈有沒有新的 APK
  const ANDB = window.ZMSAndroid && window.ZMSAndroid.getVersion ? window.ZMSAndroid : null;
  BF.ANDROID = !!ANDB;
  BF.APP = BF.IOS || BF.ANDROID;
  const PAGES = 'https://achir1015.github.io/zms-carecommunity/';
  const newer = (a, b) => { const x = a.split('.').map(Number), y = b.split('.').map(Number); for (let i = 0; i < 3; i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); } return false; };
  async function iosCall(name, params) {
    if (name === 'open_url') { await IOSB.postMessage({ cmd: 'open_url', args: [params.url] }); return {}; }
    if (name === 'update_check') {
      const t = await (await fetch(PAGES + 'ios/manifest.plist?t=' + Date.now(), { cache: 'no-store' })).text();
      const m = t.match(/<key>bundle-version<\/key>\s*<string>([^<]+)<\/string>/);
      const cur = window.ZMSIOS.version || '0';
      if (!m || !newer(m[1], cur)) return { none: true, msg: '目前已是最新版本（' + cur + '）' };
      return { version: m[1], notes: '到安裝頁按「安裝到這台 iPhone／iPad」就會更新，資料都會保留。', page: PAGES + 'ios/' };
    }
    return null;
  }
  async function androidCall(name, params) {
    if (name === 'open_url') { ANDB.openUrl(params.url); return {}; }
    if (name === 'update_check') {
      const cur = ANDB.getVersion() || '0';
      const j = await (await fetch('https://api.github.com/repos/achir1015/zms-carecommunity/releases/latest', { cache: 'no-store' })).json();
      const v = String(j.tag_name || '').replace(/^v/, '');
      const apk = (j.assets || []).find((a) => /android\.apk$/i.test(a.name));
      if (!v || !apk || !newer(v, cur)) return { none: true, msg: '目前已是最新版本（' + cur + '）' };
      return { version: v, notes: (j.body || '').slice(0, 600) + '\n\n下載後點一下 APK 安裝（覆蓋安裝，資料都會保留）。', page: apk.browser_download_url };
    }
    return null;
  }
  BF.LOCAL = {
    async call(name, params) {
      if ((IOSB || ANDB) && (name === 'open_url' || name === 'update_check')) {
        try { return await (IOSB ? iosCall : androidCall)(name, params || {}); } catch (e) {
          if (name === 'update_check' && e instanceof TypeError) throw new Error('沒有連上網路，無法檢查更新；其他功能不用網路也能用。');
          throw e;
        }
      }
      const r = await this._call(name, params);
      if (IOSB && name === 'state' && r) { r.platform = 'ios'; r.version = window.ZMSIOS.version || r.version; }
      if (ANDB && name === 'state' && r) { r.platform = 'android'; r.version = ANDB.getVersion() || r.version; }
      return r;
    },
    _call(name, params) {
      return new Promise((res, rej) => {
        const id = ++seq;
        wait.set(id, { res, rej });
        worker.postMessage({ id, name, params: params || {}, sid: BF.sid });
      });
    },
  };
})();

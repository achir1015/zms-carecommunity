/* 系統設定：虛擬測試範例、使用者權限、備份還原、版本更新與桌面捷徑、語音教學、關於。 */
(function () {
  const BF = window.BF;
  const { $, h, S } = BF;
  const St = (BF.Settings = {});

  BF.views.settings = {
    async show() {
      const root = $('#v-settings');
      root.innerHTML = '';
      await BF.loadCfg();
      const sys2 = BF.can('SYS', 2), sys1 = BF.can('SYS', 1);
      const card = (icon, title, desc, btns, id) => h('div', { class: 'card scard', id: id || null }, h('div', { class: 'si' }, icon), h('div', { class: 'sb' }, h('h3', {}, title), h('p', { class: 'hint' }, desc), h('div', { class: 'row' }, btns)));
      const B = (label, fn, cls) => h('button', { class: 'btn ' + (cls || ''), onclick: fn }, label);
      const grid = h('div', { class: 'sgrid' });
      grid.append(card('🎓', '虛擬測試範例（學習與測試）', '建立「長照學園（虛擬測試群組）」：8 位虛擬成員、輔具、經驗分享、職缺、示範對話與發布草稿。可以在「虛擬測試」扮演成員跟小幫手互動，不會送到真的 LINE、不算額度，可一鍵清除（題庫、你自己建的資料不受影響）。',
        [BF.can('SANDBOX', 2) ? B('載入範例', St.loadDemo, 'primary') : null, B('🧪 到虛擬測試', () => BF.go('sandbox'), 'info'), BF.can('SANDBOX', 2) ? B('清除範例', clearDemo) : null], 'set-demo'));
      if (sys1) grid.append(card('👥', '使用者與權限', '系統管理員、群組版主、小編、知識庫審核員、學員各自的帳號；權限分「LINE 連線、發布訊息、AI 小幫手、知識庫、虛擬測試、系統」，每項可設無／查詢／維護。', [B('使用者', users, 'primary'), B('操作紀錄', audit)], 'set-users'));
      if (sys2) grid.append(card('💾', '備份與還原', (BF.WEB ? (BF.IOS ? '資料存在這台 iPhone／iPad 的 App 裡（刪除 App 就會不見），請定期按「立即備份」存到「檔案」或傳到 LINE。' : BF.ANDROID ? '資料存在這支手機的 App 裡（解除安裝 App 就會不見），請定期按「立即備份」：備份檔會存到「下載/長照社群經營」，也可以傳到 LINE 或雲端硬碟。' : '線上版的資料存在這個瀏覽器裡（換瀏覽器或清除網站資料就會不見），請定期按「立即備份」下載備份檔。') : '定期備份（也可以存到隨身碟）。資料在：%LOCALAPPDATA%\\ZMSCareCommunity。') + '備份含群組、對話紀錄、知識庫、發布紀錄與設定（LINE 密鑰也在裡面，請妥善保管）。', [B('立即備份', backup, 'primary'), BF.native || BF.WEB ? B('還原…', restore) : null], 'set-backup'));
      if (BF.IOS) grid.append(card('⬆', '版本更新', '檢查有沒有新版本；有的話到安裝頁按一下就會更新，資料都會保留。', [B('檢查更新', St.update, 'primary')], 'set-update-ios'));
      if (BF.ANDROID) grid.append(card('⬆', '版本更新', '檢查有沒有新版本；有的話下載新的 APK 點一下安裝（覆蓋安裝），資料都會保留。', [B('檢查更新', St.update, 'primary')], 'set-update-android'));
      if (BF.WEB) grid.append(card('🖥', '電腦版下載', (BF.IOS ? 'iPhone／iPad 版適合學習、試用與帶著走。' : BF.ANDROID ? 'Android 版適合學習、試用與帶著走。' : '線上版每次開啟都是最新版本，適合學習與試用。') + '要接真正的 LINE 群組（取得群組 ID、推播、小幫手自動回覆），請安裝電腦版（Windows／Mac）：LINE 需要把訊息送到一台開著的電腦。', [B('前往下載', () => BF.openUrl('https://github.com/achir1015/zms-carecommunity/releases/latest'), 'primary')], 'set-update'));
      else grid.append(card('⬆', '版本更新', '從 GitHub 檢查有沒有新版本，一鍵下載安裝（資料不會被刪除）。', [B('檢查更新', St.update, 'primary'), BF.native ? B('🖥 建立桌面捷徑', shortcut) : null], 'set-update'));
      grid.append(card('ℹ', '關於與語音教學', '真人語音動態教學：一步一步帶你看「群組 ID 怎麼拿、訊息怎麼發、小幫手怎麼互動」。', [B('🔊 語音教學', () => BF.Guide.menu(), 'info'), B('關於', St.about)], 'set-about'));
      root.append(h('div', { class: 'scroll' }, grid));
    },
  };

  // ---------------------------------------------------------------- 範例
  St.loadDemo = async function () {
    if (!(await BF.confirm('載入虛擬測試範例：虛擬「長照學園」群組、8 位成員、輔具、經驗、職缺與示範對話。舊的範例會先清除；題庫和你自己建立的資料不受影響。', '載入範例'))) return;
    const b = BF.busy('載入範例中…');
    try { const r = await BF.api('demo_load'); b.close(); BF.toast('已載入：' + r.members + ' 位成員、' + r.devices + ' 項輔具、' + r.exps + ' 則經驗、' + r.jobs + ' 個職缺', 'ok'); BF.refreshLive(); BF.go('sandbox'); } catch (e) { b.close(); BF.err(e); }
  };
  async function clearDemo() {
    if (!(await BF.confirm('清除所有虛擬範例（虛擬群組、範例成員、範例知識與發布草稿）？題庫和你自己建立的資料不受影響。', '清除', true))) return;
    try { await BF.api('demo_clear'); BF.toast('已清除範例', 'ok'); BF.refreshLive(); BF.views.settings.show(); } catch (e) { BF.err(e); }
  }

  // ---------------------------------------------------------------- 使用者
  async function users() {
    let rows;
    try { rows = await BF.get('users'); } catch (e) { return BF.err(e); }
    const tbl = h('table', { class: 'tbl' }, h('tr', {}, ['帳號', '姓名', '角色', '部門', '狀態', '最近登入'].map((x) => h('th', {}, x))),
      rows.map((u) => h('tr', { class: 'click', onclick: () => editUser(u) }, h('td', {}, u.uid), h('td', {}, u.name, u.is_admin ? h('span', { class: 'badge warn' }, '管理員') : null), h('td', {}, u.role), h('td', {}, u.dept), h('td', {}, u.active ? '啟用' : h('span', { class: 'bad' }, '停用')), h('td', { class: 'hint' }, u.last_login))));
    BF.dialog({ title: '👥 使用者與權限', width: '760px', body: tbl, buttons: [{ label: '關閉', value: null }, BF.can('SYS', 2) ? { label: '＋ 新增使用者', primary: true, onClick: async () => { await editUser({ is_new: true, active: 1, perms: {} }); return true; } } : null].filter(Boolean) });
  }
  async function editUser(u) {
    if (!BF.can('SYS', 2)) return;
    const uid = BF.inp(u.uid || '', u.is_new ? {} : { disabled: true }), name = BF.inp(u.name || ''), pw = BF.inp('', { type: 'password', placeholder: u.is_new ? '至少 6 個字' : '不改請留空白' });
    const roles = S.state.roles;
    const role = BF.sel(Object.keys(roles).map((r) => [r, r]), u.role || '小編（發布＋知識庫）');
    const dept = BF.inp(u.dept || '', { placeholder: '例：照服員、督導' });
    const [ad, adC] = BF.chk('系統管理員（全部權限）', u.is_admin);
    const [ac, acC] = BF.chk('啟用', u.active);
    const perms = Object.assign({}, u.is_new ? roles[role.value] : u.perms);
    const pbox = h('table', { class: 'tbl' });
    const drawP = () => { pbox.innerHTML = ''; for (const f of S.state.funcs) { const s = BF.sel([[0, '無'], [1, '查詢'], [2, '維護']], perms[f.id] || 0, { style: { width: '90px' }, onchange: (e) => (perms[f.id] = +e.target.value) }); pbox.append(h('tr', {}, h('td', {}, h('b', {}, f.name), h('div', { class: 'hint' }, f.desc)), h('td', {}, s))); } };
    role.onchange = () => { Object.assign(perms, roles[role.value]); drawP(); };
    drawP();
    const btns = [{ label: '取消', value: null }, { label: '儲存', primary: true, onClick: async () => { await BF.api('user_save', { uid: uid.value, name: name.value, pw: pw.value, role: role.value, dept: dept.value, is_admin: adC.checked, active: acC.checked ? 1 : 0, perms, is_new: u.is_new }); BF.toast('已儲存', 'ok'); } }];
    if (!u.is_new) btns.unshift({ label: '刪除', danger: true, onClick: async () => { if (!(await BF.confirm('刪除帳號 ' + u.uid + '？', '刪除', true))) return false; await BF.api('user_delete', { uid: u.uid }); } });
    await BF.dialog({ title: u.is_new ? '新增使用者' : '修改使用者 ' + u.uid, width: '700px', body: h('div', {}, h('div', { class: 'grid3' }, BF.field('帳號', uid), BF.field('姓名', name), BF.field('密碼', pw)),
      h('div', { class: 'grid2' }, BF.field('角色範本（選了會套用權限）', role), BF.field('部門', dept)), ad, ac, pbox), buttons: btns });
  }
  async function audit() {
    let rows;
    try { rows = await BF.get('audit'); } catch (e) { return BF.err(e); }
    BF.dialog({ title: '📜 操作紀錄（最近 300 筆）', width: '820px', body: h('table', { class: 'tbl' }, rows.map((r) => h('tr', {}, h('td', { class: 'hint' }, r.at), h('td', {}, r.uid), h('td', {}, r.action), h('td', {}, r.target), h('td', { class: 'hint' }, (r.detail || '').slice(0, 80))))), buttons: [{ label: '關閉', value: null }] });
  }

  // ---------------------------------------------------------------- 備份、更新、捷徑、關於
  async function backup() {
    const b = BF.busy('備份中…');
    if (BF.WEB) {
      try { const r = await BF.api('backup', {}); b.close(); const bin = Uint8Array.from(atob(r.b64), (c) => c.charCodeAt(0));
        if (BF.ANDROID) { const o = JSON.parse(window.ZMSAndroid.saveBytes(r.name, r.b64)); if (o.status !== 'ok') throw new Error(o.message || '存檔失敗'); BF.toast('已存到「' + o.path + '」，也可以在分享選單傳到 LINE', 'ok'); return; }
        if (BF.IOS) { await fetch('/__save?name=' + encodeURIComponent(r.name), { method: 'POST', body: bin }); BF.toast('請在分享選單選「儲存到檔案」或傳到 LINE', 'ok'); return; }
        const a = h('a', { href: URL.createObjectURL(new Blob([bin], { type: 'application/octet-stream' })), download: r.name }); document.body.append(a); a.click(); a.remove();
        BF.toast('已下載備份檔：' + r.name, 'ok'); } catch (e) { b.close(); BF.err(e); }
      return;
    }
    try { const r = await BF.api('backup', {}); b.close(); const ok = await BF.dialog({ title: '備份完成', body: h('div', {}, h('p', {}, '已備份到：'), h('code', {}, r.path), h('p', { class: 'hint' }, '大小 ' + Math.round(r.size / 1024) + ' KB。建議再複製一份到隨身碟或雲端硬碟。')), buttons: [BF.native ? { label: '📂 打開資料夾', value: 'open' } : null, { label: '確定', primary: true, value: true }].filter(Boolean) }); if (ok === 'open') BF.native.reveal(r.path); } catch (e) { b.close(); BF.err(e); }
  }
  async function restore() {
    if (BF.WEB) return restoreWeb();
    const p = await BF.native.pick_file('backup');
    if (!p) return;
    if (!(await BF.confirm('用「' + p + '」還原？目前所有資料會被備份檔的內容取代！', '還原', true))) return;
    const b = BF.busy('還原中…');
    try { await BF.api('restore', { path: p }); BF.toast('還原完成，請重新登入', 'ok'); setTimeout(() => location.reload(), 1200); } catch (e) { BF.err(e); }
    b.close();
  }
  function restoreWeb() {
    const inp = h('input', BF.APP ? { type: 'file' } : { type: 'file', accept: '.sqlite' });   // iPhone 的檔案選單不認得 .sqlite，會變灰不能選
    inp.onchange = async () => {
      const f = inp.files[0];
      if (!f) return;
      if (!(await BF.confirm('用「' + f.name + '」還原？這台裝置目前所有資料會被備份檔的內容取代！', '還原', true))) return;
      const b = BF.busy('還原中…');
      try { const u8 = new Uint8Array(await f.arrayBuffer()); let bs = ''; for (let i = 0; i < u8.length; i += 32768) bs += String.fromCharCode.apply(null, u8.subarray(i, i + 32768)); await BF.api('restore', { b64: btoa(bs) }); BF.toast('還原完成，請重新登入', 'ok'); setTimeout(() => location.reload(), 1200); } catch (e) { BF.err(e); }
      b.close();
    };
    inp.click();
  }
  St.update = async function () {
    const b = BF.busy('檢查更新…');
    let r;
    try { r = await BF.get('update_check'); } catch (e) { b.close(); return BF.err(e); }
    b.close();
    if (r.none) return BF.dialog({ title: '版本更新', body: h('p', {}, r.msg || '目前已是最新版本（' + S.state.version + '）'), buttons: [{ label: '確定', primary: true }] });
    const go = await BF.dialog({ title: '有新版本 ' + r.version, width: '560px', body: h('div', {}, h('p', {}, '目前版本 ' + S.state.version + '，最新版本 ' + r.version), h('pre', { class: 'notes' }, r.notes || '')),
      buttons: [{ label: '稍後', value: null }, r.page ? { label: BF.LOCAL && S.state.platform === 'ios' ? '前往安裝頁更新' : BF.LOCAL && S.state.platform === 'android' ? '下載新版 APK' : '前往發佈頁', primary: !BF.native, value: 'page' } : null, BF.native && r.name ? { label: '下載並安裝', primary: true, value: 'install' } : null].filter(Boolean) });
    if (go === 'page') BF.native ? BF.native.open_url(r.page) : BF.LOCAL ? BF.api('open_url', { url: r.page }).catch(BF.err) : window.open(r.page);
    if (go === 'install') {
      const bb = BF.busy('下載新版中，完成後程式會自動關閉並安裝…');
      try { await BF.api('update_install', { url: r.url }); } catch (e) { bb.close(); BF.err(e); }
    }
  };
  async function shortcut() { try { await BF.api('shortcut'); BF.toast('已在桌面建立捷徑', 'ok'); } catch (e) { BF.err(e); } }
  St.about = function () {
    BF.dialog({ title: '關於', width: '540px', body: h('div', { class: 'about' }, h('img', { src: 'assets/icon-256.png' }), h('h2', {}, '資料助秘長照社群經營'), h('p', {}, '版本 ' + S.state.version),
      h('p', {}, '以長照學園 LINE 群組為主：自動取得群組 ID、發布公告／活動／職缺／每日一題、AI 小幫手在群組裡陪大家刷單一級學科、查長照輔具、分享實務經驗、媒合人力需求。'), h('p', { class: 'hint' }, S.state.credit),
      h('p', { class: 'hint' }, '教學語音：IndexTTS 真人聲音複製（台灣口音）。資料庫：MariaDB（GPL）。外出連線：Cloudflare cloudflared（Apache-2.0）。LINE 是 LY Corporation 的商標，本程式使用官方 Messaging API。AI 問答：Anthropic Claude（選用，自備金鑰）。')), buttons: [{ label: '確定', primary: true }] });
  };
})();

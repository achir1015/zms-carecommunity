/* LINE 連線：一步一步建立官方帳號、Messaging API、貼上金鑰、外出連線（Webhook）、邀請機器人進群組 → 拿到群組 ID。 */
(function () {
  const BF = window.BF;
  const { $, h, S } = BF;
  const open = (u) => (e) => { e.preventDefault(); BF.openUrl(u); };
  const A = (u, t) => h('a', { href: '#', onclick: open(u) }, t);

  BF.views.link = {
    async show() {
      const root = $('#v-link');
      let st;
      try { await BF.loadCfg(); st = await BF.get('link_status'); } catch (e) { return BF.err(e); }
      root.innerHTML = '';
      if (st.web) root.append(h('div', { class: 'webnote' }, h('b', {}, BF.IOS ? '📱 這是 iPhone／iPad 版（學習與試用）' : BF.ANDROID ? '📱 這是 Android 版（學習與試用）' : '🌐 這是線上版（學習與試用）'),
        h('div', {}, (BF.APP ? '這個版本' : '線上版') + '可以看完整的設定步驟、用「虛擬測試」群組練習小幫手與發布訊息；但 LINE 要把群組訊息送到一台一直開著的電腦，'
          + '所以要接真正的長照學園群組（取得群組 ID、推播、自動回覆），請安裝電腦版（Windows／Mac）。'),
        h('div', { class: 'row' }, h('button', { class: 'btn primary', onclick: () => BF.openUrl('https://github.com/achir1015/zms-carecommunity/releases/latest') }, '⬇ 下載電腦版'),
          h('button', { class: 'btn info', onclick: () => BF.go('sandbox') }, '🧪 到虛擬測試'))));
      const c = S.cfg, can = BF.can('LINE', 2);
      const sec = BF.inp(c.channel_secret, { placeholder: '32 個英數字', type: 'password' });
      const tok = BF.inp(c.channel_token, { placeholder: '很長的一串（長期權杖）', type: 'password' });
      const cid = BF.inp(c.channel_id, { placeholder: '例：2001234567（可不填）' });
      const keysOk = st.has_secret && st.has_token;
      const mode = BF.sel([['quick', '快速通道（免帳號；每次開程式網址會變，程式會自動更新到 LINE）'], ['token', '固定網址（Cloudflare 具名通道權杖）'], ['url', '我自己的 HTTPS 網址（例如 NAS 的 ngrok 靜態網域，轉到本機 ' + st.webhook_port + ' 埠）'], ['off', '關閉']], c.tunnel_mode);
      const ttok = BF.inp(c.tunnel_token, { type: 'password', placeholder: 'Cloudflare 通道權杖' });
      const turl = BF.inp(c.tunnel_url, { placeholder: 'https://bot.你的網域.com' });
      const extra = h('div', { class: 'grid2' }, BF.field('通道權杖', ttok), BF.field('公開網址（https://）', turl));
      const sync = () => { extra.classList.toggle('hidden', !['token', 'url'].includes(mode.value)); ttok.closest('.fld').classList.toggle('hidden', mode.value !== 'token'); };
      mode.onchange = sync;
      const [autoL, autoC] = BF.chk('外出連線網址變了，自動更新到 LINE 的 Webhook 設定', c.webhook_auto);
      const status = st.webhook_url ? h('span', { class: 'badge ok' }, '🟢 ' + st.webhook_url) : st.tunnel_error ? h('span', { class: 'badge bad' }, '⚠ ' + st.tunnel_error) : st.tunnel_running ? h('span', { class: 'badge warn' }, '連線中…') : h('span', { class: 'badge' }, '⚪ 未啟動');

      const steps = h('ol', { class: 'steps2', id: 'ln-steps' },
        h('li', { class: keysOk ? 'done' : '' }, h('h3', {}, '建立 LINE 官方帳號與 Messaging API'),
          h('div', {}, '用你的 LINE 帳號登入 ', A('https://developers.line.biz/console/', 'LINE Developers'), '：建立 Provider（例如「長照學園」）→ 建立 Messaging API channel（會一起建立 LINE 官方帳號）。'),
          h('div', { class: 'hint' }, '接著到 ', A('https://manager.line.biz/', 'LINE 官方帳號管理後台'), ' →「設定 → 帳號設定」打開「允許被加入群組或多人聊天室」；「回應設定」把「Webhook」打開、「自動回應訊息」關掉。')),
        h('li', { class: keysOk ? 'done' : '', id: 'ln-keys' }, h('h3', {}, '貼上頻道密鑰與長期權杖'),
          h('div', { class: 'hint' }, 'Basic settings 分頁最下面的「Channel secret」；Messaging API 分頁最下面的「Channel access token (long-lived)」按 Issue 產生。這兩個像鑰匙，不要給別人。'),
          h('div', { class: 'grid3' }, BF.field('Channel secret（頻道密鑰）', sec), BF.field('Channel access token（長期權杖）', tok), BF.field('Channel ID（可不填）', cid)),
          can ? h('div', { class: 'row' }, h('button', { class: 'btn primary', onclick: saveKeys }, '儲存並檢查'), st.bot_name && keysOk ? h('span', {}, '機器人：', h('b', {}, st.bot_name), ' ', st.bot_basic_id ? h('code', {}, st.bot_basic_id) : null) : null) : null),
        h('li', { class: st.webhook_url ? 'done' : '', id: 'ln-tunnel' }, h('h3', {}, '外出連線（讓 LINE 把群組訊息送到這台電腦）'),
          h('div', { class: 'hint' }, 'LINE 只會把訊息送到 HTTPS 網址（Webhook）。程式用 Cloudflare 免費加密通道，只開放 /line/webhook 一個入口，而且每則都會驗證 LINE 簽章，管理畫面不會被外人看到。電腦要開著小幫手才會回覆。'),
          BF.field('外出連線方式', mode), extra, autoL,
          h('div', { class: 'row' }, '狀態：', status),
          can ? h('div', { class: 'row', style: { marginTop: '8px' } },
            h('button', { class: 'btn primary', onclick: () => saveTunnel(mode, ttok, turl, autoC) }, '儲存並啟動'),
            h('button', { class: 'btn', onclick: setHook, disabled: !st.webhook_url }, '把網址設定到 LINE'),
            h('button', { class: 'btn', onclick: testHook, disabled: !st.webhook_url }, '請 LINE 測試連線')) : null,
          st.webhook_set ? h('div', { class: 'hint' }, '已設定到 LINE：' + st.webhook_set) : null),
        h('li', { class: st.events ? 'done' : '', id: 'ln-invite' }, h('h3', {}, '把機器人邀請進「長照學園」群組 → 自動拿到群組 ID'),
          h('div', {}, '手機打開長照學園群組 → 右上角 ≡ →「邀請」→ 搜尋官方帳號名稱' + (st.bot_basic_id ? '（' + st.bot_basic_id + '）' : '') + ' → 邀請。'),
          h('div', { class: 'answer' }, h('b', {}, '群組 ID 怎麼來的？'), h('br'),
            'LINE App 畫面上看不到群組 ID。機器人一加入群組，LINE 會送一個「join（加入）」事件到 Webhook，裡面的 source.groupId 就是群組 ID（C 開頭、33 碼）。程式會自動存到「群組」畫面，也會查出群組名稱與人數。之後群組裡任何人輸入「#群組ID」，小幫手也會回覆。'),
          h('div', { class: 'row' }, '已收到 LINE 事件：', h('b', {}, String(st.events)), st.last_event ? h('span', { class: 'hint' }, '最後一次 ' + st.last_event) : null, st.bad_sig ? h('span', { class: 'badge bad' }, '簽章錯誤 ' + st.bad_sig + ' 次（頻道密鑰可能貼錯）') : null,
            h('button', { class: 'btn', onclick: () => BF.go('groups') }, '看群組 ID ▶'))),
        h('li', {}, h('h3', {}, '還沒申請也可以先練習'), h('div', {}, '「虛擬測試」有一個模擬的長照學園群組，可以按「邀請機器人入群」看 join 事件長什麼樣子、拿到虛擬群組 ID，也能測試發布和小幫手。'),
          h('button', { class: 'btn info', onclick: () => BF.go('sandbox') }, '🧪 打開虛擬測試群組')));
      sync();
      root.append(h('div', { class: 'scroll', style: { paddingTop: '14px', maxWidth: '1100px' } }, steps,
        h('p', { class: 'hint' }, '注意：LINE「社群（OpenChat）」不能加入機器人；請使用一般「群組」。')));

      async function saveKeys() {
        const b = BF.busy('檢查中…');
        try {
          S.cfg = await BF.api('cfg', { channel_secret: sec.value.trim(), channel_token: tok.value.trim(), channel_id: cid.value.trim() });
          const r = await BF.api('line_check');
          b.close();
          BF.toast('連線成功！機器人：' + (r.bot.displayName || '') + ' ' + (r.bot.basicId || ''), 'ok');
          if (S.cfg.tunnel_mode !== 'off') await BF.api('tunnel_restart').catch(BF.err);
        } catch (e) { b.close(); BF.err(e); }
        BF.views.link.show();
      }
    },
  };
  async function saveTunnel(mode, ttok, turl, autoC) {
    const b = BF.busy('啟動外出連線（第一次會下載 Cloudflare 官方程式，約 1 分鐘）…');
    try {
      S.cfg = await BF.api('cfg', { tunnel_mode: mode.value, tunnel_token: ttok.value.trim(), tunnel_url: turl.value.trim(), webhook_auto: autoC.checked ? 1 : 0 });
      const st = await BF.api('tunnel_restart');
      b.close();
      if (st.tunnel_error) BF.toast(st.tunnel_error, 'err');
      else if (st.webhook_url) BF.toast('外出連線完成：' + st.webhook_url, 'ok');
    } catch (e) { b.close(); BF.err(e); }
    BF.views.link.show();
  }
  async function setHook() {
    try { const r = await BF.api('webhook_set'); BF.toast('已把 Webhook 設定為 ' + r.url, 'ok'); BF.views.link.show(); } catch (e) { BF.err(e); }
  }
  async function testHook() {
    const b = BF.busy('請 LINE 送一個測試事件過來…');
    try { const r = await BF.api('webhook_test'); b.close(); BF.dialog({ title: r.success ? '✅ 測試成功' : '❌ 測試失敗', body: h('div', {}, h('p', {}, r.success ? 'LINE 已經可以把群組訊息送到這台電腦。' : 'LINE 連不到：' + (r.reason || '') + ' ' + (r.detail || '')), h('pre', { class: 'notes' }, JSON.stringify(r, null, 2))) }); } catch (e) { b.close(); BF.err(e); }
  }
})();

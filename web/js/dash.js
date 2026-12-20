/* 總覽：三個主要問題的入口、今日數字、14 天訊息量、小幫手各功能使用次數、本月推播額度。 */
(function () {
  const BF = window.BF;
  const { $, h } = BF;
  const MOD = { exam: '📝 刷題', exp: '💡 經驗', device: '🦽 輔具', job: '💼 職缺', faq: '❓ 常見問答', ai: '🤖 AI 問答', menu: '📋 選單', welcome: '👋 歡迎詞', join: '🔔 入群', gid: '🆔 群組ID', push: '📣 發布' };
  BF.MOD = MOD;

  BF.views.dash = {
    async show() {
      const root = $('#v-dash');
      let d;
      try { d = await BF.get('dashboard'); } catch (e) { return BF.err(e); }
      root.innerHTML = '';
      const kpi = (t, v, s, go) => h('div', { class: 'card kpi', style: { cursor: go ? 'pointer' : '' }, onclick: go ? () => BF.go(go) : null }, h('div', { class: 'kt' }, t), h('div', { class: 'kv' }, String(v ?? 0)), h('div', { class: 'ks' }, s || ''));
      const q = d.quota || {};
      const qtxt = q.error ? '查詢失敗' : q.limit == null ? (q.used || 0) + ' 則（不限）' : (q.used || 0) + '／' + q.limit;
      const main = (d.main || [])[0];
      const howto = h('div', { class: 'grid3', id: 'ds-howto', style: { gap: '12px' } },
        card('①', '我該如何得知群組 ID？', '把 LINE 官方帳號（機器人）邀請進長照學園群組，機器人一進群組，LINE 就會把群組 ID（C 開頭 33 碼）送到這個程式，自動記錄在「群組」畫面。', main ? h('div', {}, '目前主要群組：', h('b', {}, main.name || '（未命名）'), h('br'), h('span', { class: 'gid' }, main.gid)) : null, 'link', '開始設定 LINE 連線'),
        card('②', '如何發布訊息？', '在「發布訊息」選樣板（公告、活動、職缺、每日一題或純文字），勾選群組，立即送出或排程。送到群組會用「推播」，群組裡每個人算一則額度。', h('div', {}, '本月額度：', h('b', {}, qtxt), q.estimated ? h('span', { class: 'hint' }, '（估算）') : null), 'publish', '去發布訊息'),
        card('③', '如何進行 AI BOT 互動？', '群組成員輸入「小幫手」叫出選單：刷單一級學科、查輔具、看職缺、看經驗分享，也能用 #分享、#徵才 投稿。小幫手用「回覆」不算額度；平常聊天不會被打擾。', null, 'sandbox', '到虛擬群組試試看'));
      const k = h('div', { class: 'kpis', id: 'ds-kpis' },
        kpi('LINE 連線', d.connected ? (d.link.webhook_url ? '🟢 運作中' : '🟡 未開外出連線') : '⚪ 未設定', d.basic_id || '頻道密鑰、權杖', 'link'),
        kpi('機器人所在群組', d.groups, '不含虛擬群組', 'groups'),
        kpi('今天收到訊息', d.today_in, '小幫手回覆 ' + d.today_bot + ' 則', 'bot'),
        kpi('待審核投稿', (d.pending_exp || 0) + (d.pending_job || 0), '經驗 ' + d.pending_exp + '、職缺 ' + d.pending_job, 'kb'),
        kpi('本週刷題', d.quiz_week, '題庫 ' + d.exam_total + ' 題', 'kb'),
        kpi('排程發布', d.scheduled, '本月推播 ' + qtxt, 'publish'));
      const days = [];
      for (let i = 13; i >= 0; i--) days.push(BF.dayAdd(BF.today(), -i));
      const map = Object.fromEntries((d.daily || []).map((r) => [String(r.d).slice(0, 10), r]));
      const mx = Math.max(1, ...days.map((x) => Math.max(+(map[x] || {}).i || 0, +(map[x] || {}).o || 0)));
      const bars = h('div', { class: 'bars' }, days.map((x) => { const r = map[x] || {}; return h('div', { title: x + ' 收到 ' + (r.i || 0) + '、回覆 ' + (r.o || 0) }, h('div', { style: { display: 'flex', gap: '1px', width: '100%', alignItems: 'flex-end', height: '100px' } }, h('i', { style: { height: (100 * (r.i || 0) / mx) + 'px' } }), h('i', { class: 'o', style: { height: (100 * (r.o || 0) / mx) + 'px' } })), x.slice(5)); }));
      const mods = h('table', { class: 'tbl' }, (d.modules || []).length ? d.modules.map((r) => h('tr', {}, h('td', {}, MOD[r.module] || r.module), h('td', { style: { textAlign: 'right' } }, h('b', {}, r.n)))) : h('tr', {}, h('td', { class: 'hint' }, '還沒有紀錄，先到「虛擬測試」叫小幫手看看')));
      const tops = h('table', { class: 'tbl' }, (d.top_members || []).map((r) => h('tr', {}, h('td', {}, r.name || '夥伴'), h('td', {}, '發言 ' + r.msgs), h('td', { class: 'hint' }, '用小幫手 ' + r.bot_uses))));
      root.append(h('div', { class: 'scroll', style: { paddingTop: '14px' } }, howto, k,
        h('div', { class: 'grid3', style: { gap: '12px' } },
          h('div', { class: 'card' }, h('h3', {}, '最近 14 天訊息量'), bars, h('div', { class: 'hint' }, '深綠＝收到、淺綠＝小幫手回覆')),
          h('div', { class: 'card' }, h('h3', {}, '小幫手功能使用（30 天）'), mods),
          h('div', { class: 'card' }, h('h3', {}, '最活躍成員'), tops))));
    },
  };
  function card(n, title, desc, extra, go, label) {
    return h('div', { class: 'card answer', style: { margin: 0 } }, h('h3', {}, n + ' ' + title), h('div', {}, desc), extra ? h('div', { style: { margin: '8px 0' } }, extra) : null,
      h('button', { class: 'btn primary', onclick: () => BF.go(go) }, label + ' ▶'));
  }
  BF.on('changed', () => { if (BF.S.view === 'dash') BF.views.dash.show(); });
})();

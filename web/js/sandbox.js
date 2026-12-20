/* 虛擬測試群組：不用真的 LINE 帳號，就能扮演群組成員跟小幫手互動。
 * 畫面上的每個動作都會包成和 LINE 一模一樣的 Webhook 事件，交給同一套小幫手程式處理（右邊可看事件 JSON）。 */
(function () {
  const BF = window.BF;
  const { $, h, S } = BF;
  const X = { me: '', last: null, labels: {}, timer: null, sig: '' };
  const CMDS = [
    ['大家早安', '一般聊天（安靜模式不會回）'], ['小幫手', '叫出選單'], ['小幫手 考題', '出一題單一級學科'], ['@長照小幫手 考題 感染', '用 @提及 叫小幫手'],
    ['小幫手 輔具 移位', '查輔具'], ['小幫手 推車', '同義詞：推車→輪椅'], ['小幫手 經驗 翻身', '查實務經驗'], ['小幫手 職缺 樹林', '查人力需求'],
    ['#我的成績', '看自己的刷題成績'], ['#排行', '本週刷題排行'], ['#群組ID', '問群組 ID'], ['小幫手 群組公約', '常見問答'],
    ['#分享 夜間翻身小技巧：先跟長輩說明再動作，用翻身單兩人一起拉，比較不會拉傷皮膚。', '投稿經驗（待審核）'],
    ['#徵才 地區：新北市樹林區 職缺：居家照服員 時段：週一到週五白天 薪資：時薪 220 元 聯絡：範例 0900-000-000', '投稿職缺（待審核）'],
    ['小幫手 失智長輩晚上一直想出門怎麼辦？', 'AI 問答（要先開啟並填金鑰）'],
  ];

  BF.views.sandbox = {
    async show() {
      const root = $('#v-sandbox');
      let st;
      try { st = await BF.get('sandbox_state'); } catch (e) { return BF.err(e); }
      root.innerHTML = '';
      if (!st.ready) {
        root.append(h('div', { class: 'scroll' }, h('div', { class: 'card', id: 'sb-intro', style: { maxWidth: '760px', margin: '30px auto' } },
          h('h2', {}, '🧪 虛擬測試群組（學習與測試用）'),
          h('p', {}, '這裡有一個模擬的「長照學園」群組：8 位虛擬成員、輔具、經驗分享、職缺與發布草稿。你可以扮演任何一位成員跟小幫手聊天，看看它怎麼回、LINE 送來的事件長什麼樣子。'),
          h('p', { class: 'hint' }, '不需要 LINE 官方帳號、不會用到推播額度、不會送到真的群組。不想要了可以在「系統設定」一鍵清除。'),
          BF.can('SANDBOX', 2) ? h('button', { class: 'btn primary big', id: 'sb-create', onclick: load }, '建立虛擬群組與範例') : h('p', { class: 'bad' }, '需要「虛擬測試」維護權限才能建立'))));
        return;
      }
      if (!X.me || !st.members.find((m) => m.user_id === X.me)) X.me = (st.members[0] || {}).user_id || '';
      const msgs = h('div', { class: 'ln-msgs', id: 'sb-msgs' });
      const who = BF.sel(st.members.map((m) => [m.user_id, m.name + (m.persona ? '（' + m.persona + '）' : '')]), X.me, { onchange: (e) => { X.me = e.target.value; draw(st); } });
      const box = BF.inp('', { placeholder: '輸入訊息，Enter 送出', id: 'sb-input', onkeydown: (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); send(); } } });
      const room = h('div', { class: 'ln-room', id: 'sb-room', style: { height: 'calc(100vh - 150px)' } },
        h('div', { class: 'ln-head' }, h('span', {}, '‹'), h('span', {}, (st.group.name || '長照學園') + '（' + st.members.length + '）'), h('div', { class: 'spacer' }), h('span', { class: 'badge info' }, '虛擬')),
        msgs,
        h('div', { class: 'ln-input' }, h('span', { class: 'hint' }, '我是'), who,
          h('button', { class: 'mini', title: '提及小幫手', onclick: () => { box.value = '@' + (S.cfg.bot_name || '長照小幫手') + ' ' + box.value; box.focus(); } }, '@'),
          h('button', { class: 'mini', title: '送貼圖', onclick: () => ev({ kind: 'sticker' }) }, '🧸'), box,
          h('button', { class: 'btn primary', onclick: send }, '送出')));
      const raw = h('pre', { class: 'notes', id: 'sb-raw', style: { maxHeight: '300px', fontSize: '11px', userSelect: 'text' } }, X.last ? JSON.stringify(X.last, null, 2) : '（送出訊息後，這裡會顯示 LINE 送給程式的 Webhook 事件，以及小幫手回覆的訊息 JSON）');
      const cmds = h('div', { class: 'sb-cmds', id: 'sb-cmds' }, CMDS.map(([t, d]) => h('button', { class: 'btn sm', title: t, onclick: () => { box.value = t; send(); } }, h('b', {}, t.length > 18 ? t.slice(0, 16) + '…' : t), h('small', { class: 'hint', style: { display: 'block' } }, d))));
      const can2 = BF.can('SANDBOX', 2);
      const side = h('div', { class: 'col' },
        h('div', { class: 'card' }, h('h3', {}, '試試看這些話'), h('p', { class: 'hint' }, '目前' + (S.cfg.quiet_mode ? '是「安靜模式」：一般聊天小幫手不會回，叫它才回。' : '沒有開安靜模式：每句話都會回。') + '按一下就用左邊選的成員說出來。'), cmds),
        h('div', { class: 'card', id: 'sb-events' }, h('h3', {}, '模擬群組事件'), h('div', { class: 'row' },
          h('button', { class: 'btn', onclick: () => ev({ kind: 'join' }) }, '🔔 邀請機器人入群（join）'),
          h('button', { class: 'btn', onclick: joinMember }, '👋 新成員加入'),
          can2 ? h('button', { class: 'btn', onclick: async () => { if (await BF.confirm('清空虛擬群組的聊天紀錄與刷題成績？', '清空', true)) { await BF.api('sandbox_clear').catch(BF.err); X.last = null; BF.views.sandbox.show(); } } }, '🧹 清空聊天') : null),
          h('p', { class: 'hint' }, '真的群組也一樣：機器人一被邀請進群，LINE 會送 join 事件，事件裡的 source.groupId 就是群組 ID。')),
        h('div', { class: 'card' }, h('h3', {}, '最後一次事件與回覆（JSON）'), raw));
      root.append(h('div', { class: 'two', style: { padding: '12px 0' } }, h('div', { class: 'col' }, room), side));
      draw(st);
      box.focus();
    },
    hide() { clearInterval(X.timer); X.timer = null; },
  };

  function draw(st) {
    const el = $('#sb-msgs');
    if (!el) return;
    el.innerHTML = '';
    const mem = Object.fromEntries(st.members.map((m) => [m.user_id, m]));
    let lastOut = null;
    for (const m of st.messages) {
      if (m.direction === 'in' && !['text', 'sticker', 'postback'].includes(m.kind)) { el.append(h('div', { class: 'ln-sys' }, m.text)); continue; }
      const time = h('div', { class: 'ln-time' }, String(m.at).slice(11, 16));
      if (m.direction === 'out') {
        const body = m.raw ? BF.Flex.render(m.raw, act) : h('div', { class: 'ln-text' }, m.text);
        el.append(h('div', { class: 'ln-row out' }, h('div', { class: 'ln-av bot' }, '🤖'), h('div', {}, h('div', { class: 'ln-name' }, S.cfg.bot_name || '長照小幫手'), body), time));
        lastOut = m.raw;
        continue;
      }
      const u = mem[m.user_id] || { name: m.name || '成員' };
      const content = m.kind === 'sticker' ? h('div', { class: 'ln-sticker' }, '🧸') : h('div', { class: 'ln-text' }, m.kind === 'postback' ? (X.labels[m.text] || '（按了按鈕）') : m.text);
      el.append(h('div', { class: 'ln-row' + (m.user_id === X.me ? ' me' : '') }, m.user_id === X.me ? null : h('div', { class: 'ln-av' }, (u.name || '?').slice(0, 1)),
        h('div', {}, m.user_id === X.me ? null : h('div', { class: 'ln-name' }, u.name), content), time));
      lastOut = null;
    }
    if (lastOut) { const q = BF.Flex.quick(lastOut, act); if (q) el.append(q); }   // 快速回覆只跟著最後一則
    el.scrollTop = el.scrollHeight;
    X.sig = st.messages.length + ':' + ((st.messages[st.messages.length - 1] || {}).id || 0);
    clearInterval(X.timer);
    X.timer = setInterval(poll, 4000);   // 發布訊息送到虛擬群組、其他視窗操作時也會更新
  }
  async function poll() {
    if (S.view !== 'sandbox') return BF.views.sandbox.hide();
    try {
      const st = await BF.get('sandbox_state');
      const sig = st.messages.length + ':' + ((st.messages[st.messages.length - 1] || {}).id || 0);
      if (st.ready && sig !== X.sig) draw(st);
    } catch (e) { /* 沒關係，下次再試 */ }
  }
  function act(a) {
    if (a.type === 'uri') return BF.openUrl(a.uri);
    if (a.type === 'message') { const b = $('#sb-input'); b.value = a.text; return send(); }
    if (a.type === 'postback') { X.labels[a.data] = a.displayText || a.label; return ev({ kind: 'postback', data: a.data }); }
  }
  async function send() {
    const b = $('#sb-input');
    const t = b.value.trim();
    if (!t) return;
    b.value = '';
    await ev({ kind: 'text', text: t });
  }
  async function ev(e) {
    try {
      const r = await BF.api('sandbox_event', Object.assign({ user_id: e.kind === 'join' || e.kind === 'memberJoined' ? '' : X.me }, e));
      X.last = { '① LINE 送來的事件（Webhook）': r.event, '② 小幫手的回覆（Reply Message）': r.replies.length ? r.replies : '（沒有回覆：安靜模式下沒叫小幫手，或這個功能沒開）', '③ 功能': r.module || '' };
      await BF.views.sandbox.show();
    } catch (err) { BF.err(err); }
  }
  async function joinMember() {
    const name = await BF.prompt('新成員加入', '新來的照服員', '新成員名字');
    if (name) ev({ kind: 'memberJoined', name });
  }
  async function load() {
    const b = BF.busy('建立虛擬群組與範例資料…');
    try { const r = await BF.api('demo_load'); b.close(); BF.toast('已建立：' + r.members + ' 位成員、' + r.devices + ' 項輔具、' + r.exps + ' 則經驗、' + r.jobs + ' 個職缺', 'ok'); BF.refreshLive(); BF.views.sandbox.show(); } catch (e) { b.close(); BF.err(e); }
  }
  BF.Sandbox = { load };
})();

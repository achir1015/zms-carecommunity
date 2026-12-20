/* 發布訊息：選樣板 → 填內容 → 勾群組 → 預覽（和手機一樣）→ 立即送出或排程。下方是發布紀錄。 */
(function () {
  const BF = window.BF;
  const { $, h, S } = BF;
  const P = { cur: null };
  const FIELDS = {
    text: [['text', '訊息內容', 'ta']],
    notice: [['title', '標題'], ['sub', '副標（可不填）'], ['body', '內容', 'ta'], ['button', '按鈕文字（可不填）'], ['url', '按鈕連結 https://（可不填）'], ['extra', '再補一則文字（可不填）', 'ta']],
    event: [['title', '活動名稱'], ['body', '活動說明', 'ta'], ['date', '日期時間'], ['place', '地點'], ['signup', '報名方式'], ['button', '按鈕文字（可不填）'], ['url', '報名連結 https://（可不填）']],
    job: [['area', '地區'], ['org', '機構／案場'], ['title', '職缺名稱'], ['shift', '時段'], ['pay', '薪資'], ['contact', '聯絡方式'], ['note', '其他說明', 'ta']],
    exam: [['intro', '開場白（可不填）', 'ta'], ['unit', '單元（空白＝隨機）', 'unit'], ['qid', '指定題號（空白＝隨機出一題）']],
  };

  BF.views.publish = {
    async show() {
      const root = $('#v-publish');
      root.innerHTML = '';
      let groups = [], list = [], units = [], quota = {};
      try { [groups, list] = await Promise.all([BF.get('groups'), BF.get('pushes')]); } catch (e) { return BF.err(e); }
      try { units = await BF.get('kb_units'); } catch (e) { units = []; }
      try { quota = await BF.get('quota'); } catch (e) { quota = { error: e.message }; }
      const can = BF.can('PUSH', 2);
      const cur = P.cur || (P.cur = { tpl: 'notice', data: {}, targets: groups.filter((g) => g.is_main).map((g) => g.gid) });
      const left = h('div', { class: 'col' }), right = h('div', { class: 'col' });
      const title = BF.inp(cur.title || '', { placeholder: '自己看的標題（可不填）' });
      const tpls = h('div', { class: 'tpls', id: 'pb-tpls' }, Object.entries(S.state.tpls).map(([k, v]) => h('button', { class: cur.tpl === k ? 'on' : '', onclick: () => { readForm(); cur.tpl = k; BF.views.publish.show(); } }, ({ text: '💬 ', notice: '📢 ', event: '📅 ', job: '💼 ', exam: '📝 ' })[k] + v)));
      const form = h('div', { id: 'pb-form' });
      const inputs = {};
      for (const [k, label, type] of FIELDS[cur.tpl]) {
        let el;
        if (type === 'ta') el = h('textarea', { class: 'inp', rows: k === 'text' ? 6 : 3 }, cur.data[k] || '');
        else if (type === 'unit') el = BF.sel([['', '隨機']].concat(units.map((u) => [u.unit, u.unit + '（' + u.n + ' 題）'])), cur.data[k] || '');
        else el = BF.inp(cur.data[k] || '');
        el.addEventListener('input', debPreview); el.addEventListener('change', debPreview);
        inputs[k] = el;
        form.append(BF.field(label, el));
      }
      const tg = h('div', { id: 'pb-targets' }, groups.length ? groups.map((g) => { const [l, c] = BF.chk(h('span', {}, g.name || g.gid, ' ', g.virtual ? h('span', { class: 'badge info' }, '虛擬') : h('span', { class: 'hint' }, (g.members || '?') + ' 人')), cur.targets.includes(g.gid)); c.dataset.gid = g.gid; c.onchange = debPreview; return l; }) : h('p', { class: 'hint' }, '還沒有群組：先完成 LINE 連線並邀請機器人入群，或到「虛擬測試」建立虛擬群組。'));
      const [schL, schC] = BF.chk('排程送出', !!cur.schedule_at);
      const when = BF.inp((cur.schedule_at || '').replace(' ', 'T'), { type: 'datetime-local', style: { width: '220px' } });
      left.append(h('div', { class: 'card' }, h('h3', {}, '① 選樣板'), tpls, BF.field('標題', title), h('h3', { style: { marginTop: '12px' } }, '② 填內容'), form),
        h('div', { class: 'card' }, h('h3', {}, '③ 送到哪些群組'), tg, h('div', { class: 'row' }, schL, when)),
        can ? h('div', { class: 'row', style: { marginBottom: '12px' } },
          h('button', { class: 'btn primary big', id: 'pb-send', onclick: send }, schC.checked ? '⏰ 儲存排程' : '📣 立即送出'),
          h('button', { class: 'btn', onclick: () => save(false) }, '存草稿'),
          h('button', { class: 'btn', onclick: () => { P.cur = null; BF.views.publish.show(); } }, '清空重寫')) : null);
      schC.onchange = () => { $('#pb-send').textContent = schC.checked ? '⏰ 儲存排程' : '📣 立即送出'; };
      const phone = h('div', { class: 'phone', id: 'pb-phone' });
      const costBox = h('div', { class: 'cost', id: 'pb-cost' });
      const qtxt = quota.error ? '（查詢失敗：' + quota.error + '）' : quota.limit == null ? '已用 ' + (quota.used || 0) + ' 則（方案不限則數）' : '已用 ' + (quota.used || 0) + '／' + quota.limit + ' 則' + (quota.estimated ? '（尚未連線，估算）' : '');
      right.append(h('div', { class: 'card' }, h('h3', {}, '手機上看起來像這樣'), phone), costBox,
        h('div', { class: 'hint', style: { margin: '6px 0 12px' } }, '本月推播額度：' + qtxt + '。送到群組時「群組人數」就是用掉的則數（84 人的群組送一次＝84 則）；同一次最多 5 則訊息只算一次。小幫手在群組裡的回覆不算額度。'));
      const hist = h('table', { class: 'tbl', id: 'pb-hist' }, h('tr', {}, ['標題', '群組', '狀態', '則數', ''].map((x) => h('th', {}, x))),
        list.map((p) => h('tr', {}, h('td', {}, h('b', {}, p.title), p.demo ? h('span', { class: 'badge info' }, '範例') : null, h('div', { class: 'hint' }, (S.state.tpls[p.tpl] || p.tpl) + '・' + String(p.sent_at || p.schedule_at || p.created_at).slice(0, 16)), p.result ? h('div', { class: 'hint', style: { whiteSpace: 'pre-wrap' } }, p.result) : null),
          h('td', { class: 'hint' }, p.targets.map((gid) => (groups.find((g) => g.gid === gid) || {}).name || gid.slice(0, 8)).join('、')),
          h('td', {}, { draft: h('span', { class: 'badge' }, '草稿'), scheduled: h('span', { class: 'badge info' }, '已排程'), sent: h('span', { class: 'badge ok' }, '已送出'), failed: h('span', { class: 'badge bad' }, '失敗') }[p.status]),
          h('td', {}, p.cost || 0),
          h('td', {}, can ? h('div', { class: 'row' },
            p.status !== 'sent' ? h('button', { class: 'btn sm', onclick: () => { P.cur = { id: p.id, title: p.title, tpl: p.tpl, data: p.data, targets: p.targets, schedule_at: p.schedule_at }; BF.views.publish.show(); } }, '編輯') : null,
            p.status !== 'sent' ? h('button', { class: 'btn sm primary', onclick: () => sendId(p) }, '送出') : null,
            h('button', { class: 'btn sm', onclick: async () => { await BF.api('push_copy', { id: p.id }).catch(BF.err); BF.views.publish.show(); } }, '再用一次'),
            p.status !== 'sent' ? h('button', { class: 'btn sm', onclick: async () => { if (await BF.confirm('刪除「' + p.title + '」？', '刪除', true)) { await BF.api('push_delete', { id: p.id }).catch(BF.err); BF.views.publish.show(); } } }, '刪除') : null) : null))));
      root.append(h('div', { class: 'toolbar' }, h('b', {}, cur.id ? '修改發布 #' + cur.id : '發布訊息到 LINE 群組'), h('span', { class: 'hint' }, '用 LINE 推播（Push Message）送出；虛擬群組只會出現在「虛擬測試」，不算額度。')),
        h('div', { class: 'two' }, left, h('div', { class: 'col' }, right, h('div', { class: 'card' }, h('h3', {}, '發布紀錄'), hist))));

      function readForm() {
        cur.title = title.value;
        for (const k in inputs) cur.data[k] = inputs[k].value;
        cur.targets = Array.from(tg.querySelectorAll('input[type=checkbox]')).filter((c) => c.checked).map((c) => c.dataset.gid);
        cur.schedule_at = schC.checked ? when.value : '';
      }
      let t = null;
      function debPreview() { clearTimeout(t); t = setTimeout(preview, 300); }
      async function preview() {
        readForm();
        try {
          const r = await BF.api('push_preview', { tpl: cur.tpl, data: Object.assign({}, cur.data), targets: cur.targets });
          if (cur.tpl === 'exam' && r.data.qid && !inputs.qid.value) cur.data.qid = r.data.qid, inputs.qid.value = r.data.qid;
          phone.innerHTML = '';
          r.messages.forEach((m) => phone.append(BF.Flex.render(m, (a) => BF.toast(a.type === 'uri' ? '會打開：' + a.uri : '成員按下後會送出：' + (a.displayText || a.text || a.data), 'ok'))));
          costBox.innerHTML = '';
          costBox.append('這次會用掉 ', h('b', {}, String(r.cost)), ' 則推播額度', r.cost === 0 && cur.targets.length ? '（只有虛擬群組，不算額度）' : '');
        } catch (e) { phone.innerHTML = ''; phone.append(h('div', { class: 'ln-text' }, '（' + e.message + '）')); }
      }
      async function save(sched) {
        readForm();
        const id = await BF.api('push_save', { id: cur.id, title: cur.title, tpl: cur.tpl, data: cur.data, targets: cur.targets, schedule: sched, schedule_at: cur.schedule_at });
        cur.id = id.id;
        return cur.id;
      }
      async function send() {
        try {
          readForm();
          if (!cur.targets.length) throw new Error('請勾選要送到哪個群組');
          if (schC.checked) { if (!when.value) throw new Error('請選排程時間'); await save(true); BF.toast('已排程，時間到會自動送出（程式要開著）', 'ok'); P.cur = null; return BF.views.publish.show(); }
          const r = await BF.api('push_preview', { tpl: cur.tpl, data: cur.data, targets: cur.targets });
          if (!(await BF.confirm('確定現在送出？' + (r.cost ? '會用掉 ' + r.cost + ' 則推播額度。' : '（只有虛擬群組，不算額度）'), '送出'))) return;
          const id = await save(false);
          const res = await BF.api('push_send', { id });
          BF.dialog({ title: res.ok ? '✅ 已送出' : '❌ 送出失敗', body: h('pre', { class: 'notes' }, res.results.join('\n')) });
          P.cur = null; BF.views.publish.show();
        } catch (e) { BF.err(e); }
      }
      async function sendId(p) {
        if (!(await BF.confirm('送出「' + p.title + '」？' + (p.cost ? '會用掉約 ' + p.cost + ' 則推播額度。' : ''), '送出'))) return;
        try { const res = await BF.api('push_send', { id: p.id }); BF.dialog({ title: res.ok ? '✅ 已送出' : '❌ 送出失敗', body: h('pre', { class: 'notes' }, res.results.join('\n')) }); } catch (e) { BF.err(e); }
        BF.views.publish.show();
      }
      preview();
    },
  };
})();

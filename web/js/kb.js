/* 知識庫：小幫手回答用的資料。考題（單一級學科）、實務經驗、長照輔具、人力需求（職缺）、常見問答、同義詞。
 * 群組成員用 #分享、#徵才 投稿的內容會先「待審核」，審核員按「上架」才會被查到。 */
(function () {
  const BF = window.BF;
  const { $, h } = BF;
  const K = { tab: 'exam', q: '', st: '', page: 0 };
  const TABS = [['exam', '📝 學科考題'], ['exp', '💡 實務經驗'], ['device', '🦽 長照輔具'], ['job', '💼 人力需求'], ['faq', '❓ 常見問答'], ['alias', '🔁 同義詞']];
  const PAGE = 50;
  const STAT = { pending: ['待審核', 'warn'], approved: ['已上架', 'ok'], rejected: ['不採用', 'bad'] };
  const COLS = {
    exam: [['unit', '單元'], ['stem', '題目', 'ta'], ['opt1', '選項 1'], ['opt2', '選項 2'], ['opt3', '選項 3'], ['opt4', '選項 4'], ['answer', '正確答案（1～4）', 'num'], ['explain_text', '解說', 'ta'], ['active', '使用中', 'chk']],
    exp: [['tag', '分類（例：翻身、餵食、溝通）'], ['title', '標題'], ['content', '內容', 'ta'], ['author', '分享者']],
    device: [['name', '輔具名稱'], ['keywords', '關鍵字（逗號分隔，例：移位,轉位,床邊）'], ['target', '適用對象'], ['subsidy', '補助說明', 'ta'], ['howto', '使用要點', 'ta'], ['url', '參考連結 https://'], ['active', '使用中', 'chk']],
    job: [['area', '地區'], ['org', '機構／案場'], ['title', '職缺名稱'], ['shift', '時段'], ['pay', '薪資'], ['contact', '聯絡方式'], ['note', '其他說明', 'ta'], ['expire_on', '下架日期', 'date'], ['author', '投稿者']],
    faq: [['keywords', '關鍵字（逗號分隔）'], ['question', '問題'], ['answer', '回答', 'ta'], ['active', '使用中', 'chk']],
    alias: [['word', '口語說法（例：輪椅、推車）'], ['canon', '標準關鍵字（例：輪椅）']],
  };

  BF.views.kb = {
    async show() {
      const root = $('#v-kb');
      root.innerHTML = '';
      const can = BF.can('KB', 2);
      let data, units = [];
      try {
        data = await BF.get('kb_list', { kind: K.tab, q: K.q, status: K.st, limit: PAGE, offset: K.page * PAGE });
        if (K.tab === 'exam') units = await BF.get('kb_units');
      } catch (e) { return BF.err(e); }
      const rows = K.tab === 'alias' ? data : data.rows, total = K.tab === 'alias' ? data.length : data.total;
      const tabs = h('div', { class: 'tpls', id: 'kb-tabs' }, TABS.map(([k, t]) => h('button', { class: K.tab === k ? 'on' : '', onclick: () => { Object.assign(K, { tab: k, q: '', st: '', page: 0 }); BF.views.kb.show(); } }, t)));
      const q = BF.inp(K.q, { placeholder: '搜尋…', style: { width: '200px' }, onkeydown: (e) => { if (e.key === 'Enter') { K.q = q.value.trim(); K.page = 0; BF.views.kb.show(); } } });
      let filter = null;
      if (K.tab === 'exam') filter = BF.sel([['', '全部單元']].concat(units.map((u) => [u.unit, u.unit + '（' + u.n + '）'])), K.st, { style: { width: '220px' } });
      if (K.tab === 'exp' || K.tab === 'job') filter = BF.sel([['', '全部'], ['pending', '待審核'], ['approved', '已上架'], ['rejected', '不採用']], K.st, { style: { width: '130px' } });
      if (filter) filter.onchange = () => { K.st = filter.value; K.page = 0; BF.views.kb.show(); };
      const bar = h('div', { class: 'toolbar' }, tabs, h('div', { class: 'spacer' }), q, filter,
        h('button', { class: 'btn', onclick: () => { K.q = q.value.trim(); K.page = 0; BF.views.kb.show(); } }, '搜尋'),
        can ? h('button', { class: 'btn primary', id: 'kb-add', onclick: () => edit({}) }, '＋ 新增') : null);
      const head = { exam: ['單元', '題目', '答案', ''], exp: ['狀態', '分類', '標題／內容', '分享者', ''], device: ['輔具', '關鍵字', '適用對象', ''], job: ['狀態', '地區', '職缺', '時段／薪資', '下架日', ''], faq: ['關鍵字', '問題', '回答', ''], alias: ['口語說法', '→ 標準關鍵字', ''] }[K.tab];
      const cell = (r) => ({
        exam: () => [r.unit, h('div', {}, r.stem, h('div', { class: 'hint' }, [1, 2, 3, 4].map((i) => i + '. ' + r['opt' + i]).join('　'))), h('b', {}, r.answer)],
        exp: () => [st(r.status), r.tag, h('div', {}, h('b', {}, r.title), h('div', { class: 'hint' }, (r.content || '').slice(0, 90))), r.author],
        device: () => [h('b', {}, r.name), h('span', { class: 'hint' }, r.keywords), r.target],
        job: () => [st(r.status), r.area, h('div', {}, h('b', {}, r.title || '（未填）'), h('div', { class: 'hint' }, r.org)), h('span', { class: 'hint' }, [r.shift, r.pay].filter(Boolean).join('／')), h('span', { class: r.expire_on && r.expire_on < BF.today() ? 'bad' : 'hint' }, r.expire_on || '')],
        faq: () => [h('span', { class: 'hint' }, r.keywords), r.question, h('span', { class: 'hint' }, (r.answer || '').slice(0, 80))],
        alias: () => [r.word, h('b', {}, r.canon)],
      }[K.tab]());
      const tbl = h('table', { class: 'tbl', id: 'kb-table' }, h('tr', {}, head.map((x) => h('th', {}, x))),
        rows.length ? rows.map((r) => h('tr', { class: (r.active === 0 ? 'off ' : '') + (r.demo ? 'demo' : '') }, cell(r).map((c) => h('td', {}, c)),
          h('td', {}, h('div', { class: 'row', style: { flexWrap: 'nowrap' } },
            can && r.status === 'pending' ? h('button', { class: 'btn sm primary', onclick: () => review(r, 'approved') }, '上架') : null,
            can && r.status === 'pending' ? h('button', { class: 'btn sm', onclick: () => review(r, 'rejected') }, '不採用') : null,
            can ? h('button', { class: 'btn sm', onclick: () => edit(r) }, '修改') : null,
            can ? h('button', { class: 'btn sm', onclick: () => del(r) }, '刪除') : null)))) : h('tr', {}, h('td', { class: 'hint', colspan: head.length }, '沒有資料')));
      const pages = Math.ceil(total / PAGE);
      const pager = K.tab !== 'alias' && pages > 1 ? h('div', { class: 'row', style: { justifyContent: 'center', margin: '10px 0' } },
        h('button', { class: 'btn sm', disabled: K.page === 0, onclick: () => { K.page--; BF.views.kb.show(); } }, '◀ 上一頁'), '第 ' + (K.page + 1) + '／' + pages + ' 頁（共 ' + total + ' 筆）',
        h('button', { class: 'btn sm', disabled: K.page >= pages - 1, onclick: () => { K.page++; BF.views.kb.show(); } }, '下一頁 ▶')) : h('div', { class: 'hint', style: { margin: '8px 0' } }, '共 ' + total + ' 筆');
      const tip = {
        exam: '內建 887 題照顧服務員單一級學科題目（含 AI 解說）。群組裡說「小幫手 考題」或「小幫手 考題 感染」就會出一題，按選項作答、看解說、累計成績與排行。',
        exp: '群組成員輸入「#分享 標題：內容」投稿，會先放在「待審核」。審核員確認沒有個資、沒有錯誤資訊後按「上架」，之後「小幫手 經驗 翻身」就查得到。',
        device: '「小幫手 輔具 移位」會用名稱與關鍵字找輔具卡片。同義詞表可以讓「推車」也找到「輪椅」。',
        job: '「#徵才 地區：… 職缺：… 時段：… 薪資：… 聯絡：…」投稿職缺，審核上架後「小幫手 職缺 樹林」查得到；過了下架日期自動不再顯示。',
        faq: '群組常被問的問題（群組公約、報名方式、1966 長照專線…）。訊息裡有關鍵字就回答。',
        alias: '把大家的口語說法對應到標準關鍵字，查詢時兩個都會找，例如「洗澡椅」→「沐浴椅」。',
      }[K.tab];
      root.append(bar, h('div', { class: 'scroll' }, h('div', { class: 'answer', style: { margin: '10px 0' } }, tip), tbl, pager));
    },
  };
  const st = (s) => { const x = STAT[s] || [s, '']; return h('span', { class: 'badge ' + x[1] }, x[0]); };

  async function review(r, status) {
    try { await BF.api('kb_review', { kind: K.tab, id: r.id, status }); BF.toast(status === 'approved' ? '已上架，小幫手查得到了' : '已設為不採用', 'ok'); BF.refreshLive(); BF.views.kb.show(); } catch (e) { BF.err(e); }
  }
  async function del(r) {
    const label = r.title || r.name || r.stem || r.question || r.word || '#' + r.id;
    if (!(await BF.confirm('刪除「' + String(label).slice(0, 40) + '」？', '刪除', true))) return;
    try { await BF.api('kb_delete', { kind: K.tab, id: K.tab === 'alias' ? r.word : r.id }); BF.views.kb.show(); } catch (e) { BF.err(e); }
  }
  async function edit(r) {
    const isNew = !r.id && !r.word;
    const els = {};
    const body = h('div', { class: 'kbform' });
    for (const [k, label, type] of COLS[K.tab]) {
      let el;
      if (type === 'ta') el = h('textarea', { class: 'inp', rows: k === 'content' || k === 'stem' ? 4 : 3 }, r[k] || '');
      else if (type === 'chk') { const [l, c] = BF.chk(label, isNew ? 1 : r[k]); els[k] = c; body.append(l); continue; }
      else el = BF.inp(r[k] ?? (k === 'expire_on' && isNew ? BF.dayAdd(BF.today(), +(BF.S.cfg.job_days || 30)) : ''), type === 'num' ? { type: 'number', min: 1, max: 4 } : type === 'date' ? { type: 'date' } : {});
      els[k] = el;
      body.append(BF.field(label, el));
    }
    await BF.dialog({ title: (isNew ? '新增' : '修改') + '・' + TABS.find((t) => t[0] === K.tab)[1], width: '640px', body,
      buttons: [{ label: '取消', value: null }, { label: '儲存', primary: true, onClick: async () => {
        const row = { id: r.id };
        for (const k in els) row[k] = els[k].type === 'checkbox' ? (els[k].checked ? 1 : 0) : els[k].value;
        if (K.tab === 'alias') row.old = r.word;
        await BF.api('kb_save', { kind: K.tab, row });
        BF.toast('已儲存', 'ok');
        BF.views.kb.show();
      } }] });
  }
})();

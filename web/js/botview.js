/* AI 小幫手：互動規則設定（安靜模式、觸發詞、功能開關、歡迎詞、AI 問答）＋對話紀錄（可看原始 Webhook 事件）。 */
(function () {
  const BF = window.BF;
  const { $, h, S } = BF;

  BF.views.bot = {
    async show() {
      const root = $('#v-bot');
      let groups = [], msgs = [], models = [];
      try { await BF.loadCfg(); [groups, models] = await Promise.all([BF.get('groups'), BF.get('ai_models')]); } catch (e) { return BF.err(e); }
      const gid = S.botGid || '';
      try { msgs = await BF.get('messages', { gid, limit: 200 }); } catch (e) { return BF.err(e); }
      root.innerHTML = '';
      const c = S.cfg, can = BF.can('BOT', 2);
      const name = BF.inp(c.bot_name), trig = BF.inp(c.trigger_words);
      const [qL, qC] = BF.chk('群組安靜模式：只有叫小幫手（觸發詞、@提及、# 開頭）才回覆', c.quiet_mode);
      const mods = [['mod_exam', '📝 單一級學科刷題'], ['mod_exp', '💡 實務經驗（查詢＋#分享 投稿）'], ['mod_device', '🦽 長照輔具查詢'], ['mod_job', '💼 人力需求（查職缺＋#徵才 投稿）'], ['mod_faq', '❓ 常見問答（群組公約等）'], ['gid_cmd', '🆔 「#群組ID」回覆群組 ID']].map(([k, l]) => { const [lab, ch] = BF.chk(l, c[k]); ch.dataset.k = k; return lab; });
      const [wL, wC] = BF.chk('新成員加入時自動歡迎', c.welcome_on);
      const welcome = h('textarea', { class: 'inp', rows: 4 }, c.welcome_text || '');
      const jobDays = BF.inp(c.job_days, { type: 'number', style: { width: '90px' } });
      const [aL, aC] = BF.chk('開啟 AI 問答（沒有對應指令的長照問題交給 Claude 回答）', c.mod_ai);
      const key = BF.inp(c.ai_key, { type: 'password', placeholder: 'sk-ant-…（Claude Console 申請，費用自行負擔）' });
      const model = BF.sel(models, c.ai_model);
      const lim = BF.inp(c.ai_daily_limit, { type: 'number', style: { width: '90px' } });
      const set = h('div', { class: 'col', id: 'bt-settings' },
        h('div', { class: 'card' }, h('h3', {}, '怎麼叫小幫手'), h('div', { class: 'grid2' }, BF.field('小幫手名字', name), BF.field('觸發詞（逗號分隔）', trig)), qL,
          h('div', { class: 'answer' }, '群組範例：', h('br'), '「小幫手」→ 選單　「小幫手 考題」→ 出一題　「小幫手 輔具 移位」　「小幫手 職缺 樹林」　「小幫手 經驗 翻身」', h('br'),
            '「#分享 標題：內容」投稿經驗　「#徵才 地區：… 時段：… 薪資：… 聯絡：…」投稿職缺　「#我的成績」「#排行」')),
        h('div', { class: 'card', id: 'bt-mods' }, h('h3', {}, '互動功能（對應群組四大主題）'), mods, h('div', { class: 'row' }, '職缺刊登幾天後自動下架', jobDays, '天')),
        h('div', { class: 'card' }, h('h3', {}, '歡迎新成員'), wL, BF.field('歡迎詞（{name} 會換成新成員名字）', welcome)),
        h('div', { class: 'card', id: 'bt-ai' }, h('h3', {}, '🤖 AI 問答（選用）'), aL, h('div', { class: 'grid2' }, BF.field('Claude API 金鑰', key), BF.field('模型', model)), h('div', { class: 'row' }, '每個群組每天最多', lim, '次（控制費用）'),
          h('p', { class: 'hint' }, '沒有金鑰也能用：刷題、經驗、輔具、職缺、常見問答都是用自己的知識庫回答，免費。AI 回答會附上「僅供參考」，涉及醫療會提醒以專業人員為準。'),
          can ? h('button', { class: 'btn', onclick: aiTest }, '測試 AI 回答') : null),
        can ? h('div', { style: { marginBottom: '14px' } }, h('button', { class: 'btn primary big', onclick: save }, '儲存設定')) : null);
      const gsel = BF.sel([['', '全部群組']].concat(groups.map((g) => [g.gid, (g.virtual ? '🧪 ' : '') + (g.name || g.gid)])), gid, { style: { width: '240px' }, onchange: (e) => { S.botGid = e.target.value; BF.views.bot.show(); } });
      const log = h('div', { class: 'col card', id: 'bt-log' }, h('div', { class: 'row' }, h('h3', { style: { margin: 0 } }, '對話紀錄'), gsel, h('button', { class: 'btn sm', onclick: () => BF.views.bot.show() }, '重新整理')),
        h('table', { class: 'tbl' }, msgs.map((m) => h('tr', {},
          h('td', { class: 'hint', style: { whiteSpace: 'nowrap' } }, String(m.at).slice(5)),
          h('td', { style: { whiteSpace: 'nowrap' } }, m.direction === 'in' ? (m.name || (m.user_id ? '夥伴' : '系統')) : h('b', { class: 'ok' }, '🤖 ' + (BF.MOD[m.module] || '小幫手'))),
          h('td', { style: { whiteSpace: 'pre-wrap' } }, (m.kind === 'postback' ? '🔘 按了按鈕：' : '') + (m.text || '').slice(0, 160)),
          h('td', {}, h('button', { class: 'mini', title: '看 LINE 原始 JSON（學習 Webhook 格式）', onclick: () => raw(m.id) }, '{ }'))))));
      root.append(h('div', { class: 'toolbar' }, h('b', {}, 'AI 小幫手的互動規則'), h('span', { class: 'hint' }, '平常聊天不打擾、叫了才回；回覆用 LINE「回覆訊息」不算額度。'), h('div', { class: 'spacer' }), h('button', { class: 'btn info', onclick: () => BF.go('sandbox') }, '🧪 到虛擬群組測試')),
        h('div', { class: 'two' }, set, log));

      async function save() {
        const v = { bot_name: name.value.trim() || '長照小幫手', trigger_words: trig.value, quiet_mode: qC.checked ? 1 : 0, welcome_on: wC.checked ? 1 : 0, welcome_text: welcome.value, job_days: jobDays.value, mod_ai: aC.checked ? 1 : 0, ai_key: key.value.trim(), ai_model: model.value, ai_daily_limit: lim.value };
        set.querySelectorAll('#bt-mods input[type=checkbox]').forEach((x) => (v[x.dataset.k] = x.checked ? 1 : 0));
        try { S.cfg = await BF.api('cfg', v); BF.toast('已儲存，馬上生效', 'ok'); } catch (e) { BF.err(e); }
      }
      async function aiTest() {
        await save();
        const b = BF.busy('AI 思考中…');
        try { const r = await BF.api('ai_test', { q: '照顧長輩時怎麼預防跌倒？' }); b.close(); BF.dialog({ title: '🤖 AI 回答測試', body: h('div', { class: 'ln-text', style: { maxWidth: 'none' } }, r.answer) }); } catch (e) { b.close(); BF.err(e); }
      }
    },
  };
  async function raw(id) {
    try { const r = await BF.get('message_raw', { id }); BF.dialog({ title: 'LINE 原始資料（JSON）', width: '720px', body: h('pre', { class: 'notes', style: { maxHeight: '60vh', userSelect: 'text' } }, JSON.stringify(r, null, 2)) }); } catch (e) { BF.err(e); }
  }
  BF.on('changed', () => { if (BF.S.view === 'bot') BF.views.bot.show(); });
})();

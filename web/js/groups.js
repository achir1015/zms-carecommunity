/* 群組：機器人所在的群組（自動記錄群組 ID）、成員、身分標記。 */
(function () {
  const BF = window.BF;
  const { $, h } = BF;
  const PERSONA = ['', '新人', '照服員', '機構', '家屬'];

  BF.views.groups = {
    async show() {
      const root = $('#v-groups');
      let rows;
      try { rows = await BF.get('groups'); } catch (e) { return BF.err(e); }
      root.innerHTML = '';
      const can = BF.can('LINE', 2);
      const bar = h('div', { class: 'toolbar' }, h('b', {}, '機器人所在的 LINE 群組'), h('span', { class: 'hint' }, '機器人被邀請進群組時自動新增；群組 ID 可以點兩下全選複製。'), h('div', { class: 'spacer' }),
        can ? h('button', { class: 'btn', id: 'gp-add', onclick: addGroup }, '＋ 手動輸入群組 ID') : null);
      const tbl = h('table', { class: 'tbl', id: 'gp-table' }, h('tr', {}, ['群組', '群組 ID', '人數', '機器人', '今天訊息', '最後訊息', ''].map((x) => h('th', {}, x))),
        rows.length ? rows.map((g) => h('tr', {},
          h('td', {}, h('b', {}, g.name || '（未命名）'), g.is_main ? h('span', { class: 'badge ok' }, '主要群組') : null, g.virtual ? h('span', { class: 'badge info' }, '虛擬測試') : null, g.note ? h('div', { class: 'hint' }, g.note) : null),
          h('td', {}, h('span', { class: 'gid' }, g.gid), ' ', h('button', { class: 'mini', onclick: async () => { await BF.copyText(g.gid); BF.toast('已複製群組 ID', 'ok'); } }, '複製')),
          h('td', {}, g.members || '—', h('div', { class: 'hint' }, '認識 ' + g.known + ' 人')),
          h('td', {}, g.status === 'in' ? h('span', { class: 'badge ok' }, '在群組') : h('span', { class: 'badge bad' }, '已離開')),
          h('td', {}, g.today), h('td', { class: 'hint' }, g.last_at || ''),
          h('td', {}, h('div', { class: 'row' },
            h('button', { class: 'btn sm', onclick: () => members(g) }, '成員'),
            h('button', { class: 'btn sm', onclick: () => { BF.S.botGid = g.gid; BF.go('bot'); } }, '對話'),
            can && !g.virtual ? h('button', { class: 'btn sm', onclick: () => refresh(g) }, '向 LINE 更新') : null,
            can ? h('button', { class: 'btn sm', onclick: () => edit(g) }, '修改') : null)))) :
          h('tr', {}, h('td', { colspan: 7, class: 'empty' }, '還沒有群組。完成「LINE 連線」後把機器人邀請進長照學園群組，這裡就會出現群組 ID；或先到「虛擬測試」建立虛擬群組練習。')));
      root.append(bar, h('div', { class: 'scroll' }, tbl,
        h('div', { class: 'answer' }, h('h3', {}, '為什麼要知道群組 ID？'),
          '「發布訊息」用推播（push）送到群組時，要指定群組 ID；程式已經幫你記好，發布時直接勾選群組名稱就可以。群組 ID 只能搭配你的頻道權杖使用，別人拿到也無法發訊息。')));
    },
  };
  async function refresh(g) {
    try { const r = await BF.api('group_refresh', { gid: g.gid }); BF.toast('已更新：' + r.name + '（' + r.members + ' 人）', 'ok'); BF.views.groups.show(); } catch (e) { BF.err(e); }
  }
  async function edit(g) {
    const name = BF.inp(g.name), note = BF.inp(g.note), mem = BF.inp(g.members, { type: 'number' });
    const [mainL, mainC] = BF.chk('這是主要經營的群組（長照學園）', g.is_main);
    const btns = [{ label: '取消', value: null }, { label: '儲存', primary: true, onClick: async () => { await BF.api('group_save', { gid: g.gid, name: name.value, note: note.value, members: mem.value, is_main: mainC.checked }); BF.views.groups.show(); } }];
    if (!g.virtual) btns.unshift({ label: '刪除紀錄', danger: true, onClick: async () => { if (!(await BF.confirm('只刪除程式裡的紀錄（機器人不會離開群組）？', '刪除', true))) return false; await BF.api('group_delete', { gid: g.gid }); BF.views.groups.show(); } });
    await BF.dialog({ title: '修改群組', width: '560px', body: h('div', {}, BF.field('群組名稱', name), BF.field('人數（推播費用估算用）', mem), BF.field('備註', note), mainL), buttons: btns });
  }
  async function addGroup() {
    const gid = BF.inp('', { placeholder: 'C 開頭 33 碼' }), name = BF.inp('');
    await BF.dialog({ title: '手動輸入群組 ID', width: '520px', body: h('div', {}, h('p', { class: 'hint' }, '一般不需要：機器人加入群組時會自動記錄。'), BF.field('群組 ID', gid), BF.field('群組名稱', name)),
      buttons: [{ label: '取消', value: null }, { label: '加入', primary: true, onClick: async () => { await BF.api('group_add', { gid: gid.value, name: name.value }); BF.views.groups.show(); } }] });
  }
  async function members(g) {
    let rows;
    try { rows = await BF.get('members', { gid: g.gid }); } catch (e) { return BF.err(e); }
    const can = BF.can('LINE', 2);
    const tbl = h('table', { class: 'tbl' }, h('tr', {}, ['成員', '身分', '發言', '用小幫手', '最後出現'].map((x) => h('th', {}, x))),
      rows.map((m) => h('tr', {}, h('td', {}, m.name || '夥伴', h('div', { class: 'hint' }, m.user_id)),
        h('td', {}, can ? BF.sel(PERSONA.map((p) => [p, p || '—']), m.persona, { style: { width: '100px' }, onchange: (e) => BF.api('member_persona', { gid: g.gid, user_id: m.user_id, persona: e.target.value }).catch(BF.err) }) : m.persona),
        h('td', {}, m.msgs), h('td', {}, m.bot_uses), h('td', { class: 'hint' }, m.last_at || ''))));
    BF.dialog({ title: '👥 ' + (g.name || g.gid) + ' 的成員（有發言才會出現）', width: '780px', body: rows.length ? tbl : h('p', { class: 'empty' }, '還沒有成員發言'), buttons: [{ label: '關閉', value: null }] });
  }
})();

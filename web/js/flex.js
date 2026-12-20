/* LINE 訊息畫法：把 LINE 訊息物件（純文字、Flex 卡片、快速回覆）畫成和手機上差不多的樣子。
 * 虛擬測試群組、發布預覽共用。按鈕按下去會呼叫 onAction(action)。 */
(function () {
  const BF = window.BF;
  const { h } = BF;
  const F = (BF.Flex = {});
  const SIZE = { xxs: 11, xs: 12, sm: 13, md: 15, lg: 17, xl: 19, xxl: 22 };
  const GAP = { none: 0, xs: 2, sm: 4, md: 8, lg: 12, xl: 16, xxl: 20 };
  const px = (v, def) => (v == null ? def : GAP[v] != null ? GAP[v] : parseInt(v, 10) || def);

  function comp(c, on) {
    if (!c) return null;
    if (c.type === 'box') {
      const el = h('div', { class: 'fx-box fx-' + c.layout });
      el.style.gap = px(c.spacing, c.layout === 'baseline' ? 4 : 0) + 'px';
      if (c.backgroundColor) el.style.background = c.backgroundColor;
      if (c.paddingAll) el.style.padding = px(c.paddingAll, 0) + 'px';
      if (c.margin) el.style.marginTop = px(c.margin, 0) + 'px';
      if (c.flex != null) el.style.flex = c.flex;
      (c.contents || []).forEach((x) => { const k = comp(x, on); if (k) el.append(k); });
      return el;
    }
    if (c.type === 'text') {
      const el = h('div', { class: 'fx-text' }, c.text || '');
      el.style.fontSize = (SIZE[c.size] || 14) + 'px';
      if (c.weight === 'bold') el.style.fontWeight = '700';
      if (c.color) el.style.color = c.color;
      if (c.align) el.style.textAlign = c.align === 'end' ? 'right' : c.align;
      if (c.flex != null) el.style.flex = c.flex;
      if (c.margin) el.style.marginTop = px(c.margin, 0) + 'px';
      if (!c.wrap) el.classList.add('nowrap');
      return el;
    }
    if (c.type === 'button') {
      const a = c.action || {};
      const el = h('button', { class: 'fx-btn ' + (c.style || 'link'), title: a.type === 'uri' ? a.uri : (a.data || a.text || ''), onclick: (e) => { e.stopPropagation(); on && on(a); } }, a.label || '');
      if (c.style === 'primary' && c.color) el.style.background = c.color;
      if (c.flex != null) el.style.flex = c.flex;
      return el;
    }
    if (c.type === 'separator') return h('hr', { class: 'fx-sep', style: c.margin ? { marginTop: px(c.margin, 0) + 'px' } : null });
    if (c.type === 'image') return h('img', { class: 'fx-img', src: c.url, alt: '' });
    if (c.type === 'filler' || c.type === 'spacer') return h('div', { style: { flex: 1 } });
    return null;
  }
  function bubble(b, on) {
    const el = h('div', { class: 'fx-bubble ' + (b.size || '') });
    ['header', 'hero', 'body', 'footer'].forEach((k) => { if (b[k]) { const x = comp(b[k], on); x.classList.add('fx-' + k); el.append(x); } });
    return el;
  }
  // 畫一則 LINE 訊息物件
  F.render = function (m, on) {
    if (!m) return h('div');
    if (m.type === 'text') return h('div', { class: 'ln-text' }, m.text || '');
    if (m.type === 'sticker') return h('div', { class: 'ln-sticker' }, '🧸');
    if (m.type === 'flex') {
      const c = m.contents || {};
      if (c.type === 'carousel') return h('div', { class: 'fx-carousel' }, (c.contents || []).map((b) => bubble(b, on)));
      return bubble(c, on);
    }
    return h('div', { class: 'ln-text' }, '[' + m.type + ']');
  };
  F.quick = function (m, on) {
    const items = (m && m.quickReply && m.quickReply.items) || [];
    if (!items.length) return null;
    return h('div', { class: 'ln-quick' }, items.map((it) => h('button', { onclick: () => on && on(it.action) }, it.action.label)));
  };
})();

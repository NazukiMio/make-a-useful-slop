import { el, safeSwatch } from './dom.js';

const BUILTIN_SPECIMEN_IDS = new Set([
  'editorial-paper',
  'utilitarian-grid',
  'warm-studio',
  'studio-bento-sample',
  'kinetic-poster',
]);

export function packKeyOf(pack) {
  return `${pack?.source || 'builtin'}:${pack?.id || ''}`;
}

export function packSwatches(pack, theme = 'light') {
  const tok = theme === 'dark' && pack?.tokens?.dark && Object.keys(pack.tokens.dark).length
    ? pack.tokens.dark
    : (pack?.tokens?.light || {});
  const bg = safeSwatch(tok['--ui-bg'] || tok['--bg-canvas-start'], theme === 'dark' ? '#16191e' : '#f4f5f7');
  const ink = safeSwatch(tok['--ui-text'] || tok['--text-primary'], theme === 'dark' ? '#f0f2f5' : '#121417');
  const accent = safeSwatch(tok['--ui-accent'] || tok['--accent-coral'] || tok['--accent-primary'], '#1d4ed8');
  return [bg, ink, accent];
}

function buildBuiltinMini(packId, theme, schematic) {
  const mode = theme === 'dark' ? 'dark' : 'light';
  const clsSuffix = schematic ? ' specimen-thumb' : '';

  if (packId === 'editorial-paper') {
    return el(
      'div',
      { className: `specimen-canvas mini-editorial${clsSuffix}`, 'data-spec-theme': mode },
      el(
        'div',
        { className: 'mini-ed-top' },
        el('span', { className: 'mini-ed-title' }, '十二月日常手账'),
        el('span', { className: 'mini-ed-vol' }, 'VOL. 14 · LEDGER'),
      ),
      el(
        'div',
        { className: 'mini-ed-rows' },
        el('div', { className: 'mini-ed-row' }, el('span', {}, '01 本月账户结余'), el('strong', {}, '¥12,480.00')),
        el('div', { className: 'mini-ed-row' }, el('span', {}, '02 南山书店购书'), el('strong', {}, '¥168.00')),
        el('div', { className: 'mini-ed-row' }, el('span', {}, '03 等宽数字对齐'), el('strong', {}, 'TABULAR')),
      ),
      el(
        'div',
        { className: 'mini-ed-foot' },
        el('span', {}, '校样纸面 · 行高 1.68'),
        el('span', { className: 'mini-ed-stamp' }, '开始记账'),
      ),
    );
  }

  if (packId === 'utilitarian-grid') {
    return el(
      'div',
      { className: `specimen-canvas mini-utilitarian${clsSuffix}`, 'data-spec-theme': mode },
      el(
        'div',
        { className: 'mini-ut-rail' },
        el('span', { className: 'mini-ut-logo' }),
        el('span', { className: 'mini-ut-bar' }),
        el('span', { className: 'mini-ut-bar short' }),
        el('span', { className: 'mini-ut-bar' }),
      ),
      el(
        'div',
        { className: 'mini-ut-main' },
        el(
          'div',
          { className: 'mini-ut-head' },
          el('strong', {}, '工作台发布状态'),
          el('span', { className: 'mini-ut-btn' }, '执行检查'),
        ),
        el(
          'div',
          { className: 'mini-ut-kpis' },
          el('div', { className: 'mini-ut-kpi' }, el('b', {}, '99.4%'), el('span', {}, '门禁通过')),
          el('div', { className: 'mini-ut-kpi' }, el('b', {}, '14ms'), el('span', {}, '响应')),
          el('div', { className: 'mini-ut-kpi' }, el('b', {}, '5/5'), el('span', {}, '规则')),
        ),
        el(
          'div',
          { className: 'mini-ut-table' },
          el('div', { className: 'mini-ut-tr' }, el('span', {}, 'build-check'), el('strong', {}, 'PASS')),
          el('div', { className: 'mini-ut-tr' }, el('span', {}, 'policy-lint'), el('strong', {}, 'READY')),
        ),
      ),
    );
  }

  if (packId === 'warm-studio' || packId === 'studio-bento-sample') {
    return el(
      'div',
      { className: `specimen-canvas mini-warm${clsSuffix}`, 'data-spec-theme': mode },
      el(
        'div',
        { className: 'mini-wm-grid' },
        el(
          'div',
          { className: 'mini-wm-card' },
          el(
            'div',
            {},
            el('span', { className: 'mini-wm-kicker' }, '工作台 · 留白优先'),
            el('div', { className: 'mini-wm-h' }, '轻盈聚焦的功能工坊'),
            el('div', { className: 'mini-wm-p' }, '暖白层次区隔主次，仅留一处陶土橙动作。'),
          ),
          el('span', { className: 'mini-wm-cta' }, '继续下一步'),
        ),
        el(
          'div',
          { className: 'mini-wm-card' },
          el(
            'div',
            {},
            el('span', { className: 'mini-wm-kicker' }, '字阶与对比度'),
            el('div', { className: 'mini-wm-aa' }, 'Aa 16px'),
          ),
          el(
            'div',
            { className: 'mini-wm-dots' },
            el('span', { className: 'mini-wm-dot mini-wm-dot-bg' }),
            el('span', { className: 'mini-wm-dot mini-wm-dot-ink' }),
            el('span', { className: 'mini-wm-dot mini-wm-dot-accent' }),
          ),
          el('div', { className: 'mini-wm-note' }, '无卡片墙堆砌'),
        ),
      ),
    );
  }

  return el(
    'div',
    { className: `specimen-canvas mini-kinetic${clsSuffix}`, 'data-spec-theme': mode },
    el(
      'div',
      { className: 'mini-kp-bar' },
      el('span', {}, 'ISSUE 09 · EXHIBITION'),
      el('span', { className: 'mini-kp-tag' }, '12.14 — 01.08'),
    ),
    el(
      'div',
      { className: 'mini-kp-split' },
      el(
        'div',
        { className: 'mini-kp-left' },
        el('div', { className: 'mini-kp-h' }, '活字、纸张与非对称版面'),
        el('div', { className: 'mini-kp-p' }, '三十位独立字体排印师的实验样张与版面展。'),
      ),
      el(
        'div',
        { className: 'mini-kp-box' },
        el('div', {}, el('div', { className: 'mini-kp-num' }, '142'), el('div', { className: 'mini-kp-sub' }, '展出原件数')),
        el('span', { className: 'mini-kp-btn' }, '预约观展 →'),
      ),
    ),
  );
}

/**
 * Render an interactive-safe miniature specimen preview for built-in and personal style packs.
 */
export function renderSpecimenThumb(pack, zh, { theme = 'light', schematic = true } = {}) {
  if (Array.isArray(pack?.preview_images) && pack.preview_images.length > 0) {
    return el(
      'div',
      { className: 'specimen-canvas' },
      el('img', {
        className: 'specimen-thumb-img',
        src: pack.preview_images[0],
        alt: `${zh.subtitle} 预览图`,
      }),
    );
  }

  if (BUILTIN_SPECIMEN_IDS.has(pack?.id)) {
    return buildBuiltinMini(pack.id, theme, schematic);
  }

  if (pack?.card_preview_html) {
    return el(
      'div',
      { className: 'specimen-canvas' },
      el(
        'div',
        { className: 'scaled-stage', 'data-base-w': '1024' },
        el('iframe', {
          className: 'scaled-stage-iframe',
          sandbox: '',
          tabIndex: -1,
          'aria-hidden': 'true',
          title: `${zh.subtitle} 预览`,
          srcdoc: pack.card_preview_html,
        }),
      ),
    );
  }

  const [bg, ink, accent] = packSwatches(pack, theme);
  const accContrast = safeSwatch(pack?.tokens?.light?.['--ui-accent-contrast'], '#ffffff');
  return el(
    'div',
    {
      className: 'specimen-canvas specimen-type-fallback',
      style: { backgroundColor: bg, color: ink },
    },
    el('span', { className: 'specimen-fallback-aa' }, 'Aa'),
    el(
      'span',
      {
        className: 'specimen-fallback-tag',
        style: schematic
          ? { borderColor: ink, color: ink, backgroundColor: 'transparent' }
          : { backgroundColor: accent, color: accContrast },
      },
      zh.subtitle,
    ),
  );
}

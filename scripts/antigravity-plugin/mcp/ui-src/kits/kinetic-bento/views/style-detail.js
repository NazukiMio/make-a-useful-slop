import { isSafeColor, parseSpecimenSlides } from '../../../core/validators.js';
import { CATEGORY_LABELS } from '../../../core/store.js';
import { localizePack } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';

function wrapSandboxSlide(innerHtml, cssVars = {}, headCss = '', mode = 'light') {
  const varsStr = Object.entries(cssVars)
    .map(([k, v]) => `${k}:${String(v).replace(/[<>]/g, '')};`)
    .join('');
  return `<!DOCTYPE html><html lang="zh-CN" data-theme="${mode === 'dark' ? 'dark' : 'light'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${headCss}\n:root,[data-theme="${mode === 'dark' ? 'dark' : 'light'}"]{${varsStr}}\nhtml,body{margin:0;padding:0;background:var(--ui-bg,#f6f4ec);color:var(--ui-text,#141413);overflow-x:hidden;}</style></head><body>${innerHtml}</body></html>`;
}

export function renderStyleDetailView(state, actions) {
  const pack = state.selectedPack;
  if (!pack) {
    return el(
      'section',
      { className: 'panel-box empty-state' },
      el('p', {}, '请先在「前端风格」中挑选一套风格。'),
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.navigate('styles') }, '返回前端风格'),
    );
  }

  const zh = localizePack(pack);
  const packKey = state.selectedPackKey || `${pack.source || 'builtin'}:${pack.id}`;
  const detail = state.packDetails[packKey] || state.packDetails[pack.id] || { design_md: '', specimen_html: '' };
  const parsed = parseSpecimenSlides(detail.specimen_html);
  const mode = state.specimenTheme || 'light';
  const darkTokens = pack.tokens?.dark && Object.keys(pack.tokens.dark).length ? pack.tokens.dark : null;
  const lightTokens = pack.tokens?.light && Object.keys(pack.tokens.light).length ? pack.tokens.light : null;
  const tokens = mode === 'dark' ? (darkTokens || lightTokens || {}) : (lightTokens || {});

  const bgHex = safeSwatch(tokens['--ui-bg'], mode === 'dark' ? '#111110' : '#f6f4ec');
  const surfaceHex = safeSwatch(tokens['--ui-surface'], mode === 'dark' ? '#1b1b18' : '#ffffff');
  const mutedHex = safeSwatch(tokens['--ui-surface-muted'], mode === 'dark' ? '#262520' : '#ebe6d7');
  const borderHex = safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#3a3832' : '#141413');
  const textHex = safeSwatch(tokens['--ui-text'], mode === 'dark' ? '#f6f4ec' : '#141413');
  const accentHex = safeSwatch(tokens['--ui-accent'], mode === 'dark' ? '#c8f135' : '#d9381e');
  const accentInkHex = safeSwatch(tokens['--ui-accent-contrast'], mode === 'dark' ? '#111110' : '#fffdf7');
  const radiusVal = String(tokens['--ui-radius'] || '0px');
  const displayFont = String(tokens['--ui-font-display'] || 'inherit');
  const isDraftSelected = state.draftPackIds.includes(packKey) || (pack.source === 'builtin' && state.draftPackIds.includes(pack.id));
  const infoOpen = Boolean(state.openDrawers?.detailInfoDrawer);

  // 1. Dribbble-style Top Single-Row Bar
  const topBar = el(
    'header',
    { className: 'panel-box deck-header' },
    el(
      'div',
      { className: 'deck-header-left' },
      el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.navigate('styles') }, '← 返回'),
      el('h2', { className: 'deck-title' }, zh.subtitle),
      el('span', { className: 'badge' }, pack.source === 'personal' ? '个人收藏' : '内置'),
    ),
    el(
      'div',
      { className: 'deck-header-actions' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline btn-compact',
          onClick: () => actions.setSpecimenTheme(mode === 'dark' ? 'light' : 'dark'),
        },
        mode === 'dark' ? '暗色样张' : '亮色样张',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn btn-compact ${infoOpen ? 'btn-ink' : 'btn-outline'}`,
          'aria-expanded': infoOpen ? 'true' : 'false',
          onClick: () => actions.toggleDrawer('detailInfoDrawer'),
        },
        '(i) 标签与规范',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn btn-compact ${isDraftSelected ? 'btn-ink' : 'btn-accent'}`,
          onClick: () => actions.toggleDraftPack(packKey),
        },
        isDraftSelected ? '已选入对比' : '选入对比',
      ),
    ),
  );

  // On-demand (i) Drawer (Dribbble Shot details modal style — secondary specs tucked away)
  const customTags = pack.tags?.custom || [];
  let newTagInputEl;
  const infoDrawer = infoOpen
    ? el(
        'aside',
        { className: 'panel-box editorial-block', 'aria-label': '风格标签与技术规范' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '标签、适用边界与档案'),
          el(
            'div',
            { className: 'btn-row' },
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline btn-compact',
                onClick: async () => {
                  const exported = await actions.exportPackBundle(pack.id, pack.source);
                  if (exported) {
                    actions.navigate('styles', '', { openDrawer: 'bundleDrawer', scrollTo: 'bundle-drawer', preserveToast: true });
                  }
                },
              },
              '导出档案',
            ),
            pack.source === 'personal'
              ? (state.confirmDeletePackId === packKey
                  ? el(
                      'div',
                      { className: 'btn-row' },
                      el('button', { type: 'button', className: 'btn btn-danger btn-compact', onClick: () => actions.deletePersonalPack(pack.id) }, '确认删除'),
                      el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.setConfirmDeletePack('') }, '取消'),
                    )
                  : el('button', { type: 'button', className: 'btn btn-danger btn-compact', onClick: () => actions.setConfirmDeletePack(packKey) }, '删除'))
              : null,
          ),
        ),
        zh.notFor.length ? el('p', { className: 'not-for-note' }, `慎用场景：${zh.notFor.join(' · ')}`) : null,
        el(
          'div',
          { className: 'trait-section' },
          el('strong', {}, '自定义标签'),
          el(
            'div',
            { className: 'chip-row' },
            ...(customTags.length
              ? customTags.map((t) =>
                  el(
                    'span',
                    { className: 'chip chip-ok' },
                    el('span', {}, t),
                    pack.source === 'personal'
                      ? el(
                          'button',
                          {
                            type: 'button',
                            className: 'chip-del',
                            'aria-label': `删除标签 ${t}`,
                            onClick: () => actions.updatePackTags(pack.id, customTags.filter((x) => x !== t)),
                          },
                          '×',
                        )
                      : null,
                  ),
                )
              : [el('span', { className: 'help-note' }, '暂无自定义标签')]),
          ),
          pack.source === 'personal'
            ? el(
                'div',
                { className: 'inline-add-row' },
                (newTagInputEl = el('input', {
                  type: 'text',
                  className: 'input-field',
                  'data-focus-key': 'pack-custom-tag',
                  value: state.uiDrafts?.newPackTag || '',
                  placeholder: '输入标签，例如 Landing Page',
                  onInput: (e) => actions.setUiDraft('newPackTag', e.target.value),
                })),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline btn-compact',
                    onClick: () => {
                      const tagVal = newTagInputEl.value.trim();
                      if (!tagVal) {
                        actions.reportValidationError('请先填写标签名。');
                        return;
                      }
                      actions.updatePackTags(pack.id, [...customTags, tagVal]);
                    },
                  },
                  '+ 添加',
                ),
              )
            : el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-outline btn-compact',
                  style: { alignSelf: 'flex-start' },
                  onClick: () => actions.cloneBuiltinToPersonal(pack),
                },
                '收藏为个人版本以便打标签',
              ),
        ),
        (detail.design_md || Object.keys(tokens).length)
          ? el(
              'details',
              { className: 'disclosure-inline' },
              el('summary', {}, '设计规范原文与 CSS 变量'),
              el(
                'div',
                { className: 'disclosure-body' },
                detail.design_md ? el('pre', { className: 'design-md-pre' }, detail.design_md) : null,
                Object.keys(tokens).length
                  ? el('div', { className: 'token-grid' }, ...Object.entries(tokens).map(([k, v]) => el('div', { className: 'mono-sm' }, `${k}: ${v}`)))
                  : null,
              ),
            )
          : null,
      )
    : null;

  // 2. Hero Full-Frame Real Showcase (Awwwards Monet 100 / Dribbble Shot style)
  const imgs = pack.preview_images || [];
  let heroContent;
  if (imgs.length > 0) {
    const imgIdx = Math.max(0, Math.min(imgs.length - 1, state.slideIndex || 0));
    heroContent = el(
      'div',
      { className: 'awwwards-hero-frame' },
      el('img', { className: 'awwwards-hero-img', src: imgs[imgIdx], alt: `${zh.subtitle} 截图 ${imgIdx + 1}` }),
      imgs.length > 1
        ? el(
            'div',
            { className: 'hero-img-controls' },
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(-1, imgs.length) }, '‹ 上一张'),
            el('span', { className: 'badge badge-ink' }, `${imgIdx + 1} / ${imgs.length}`),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(1, imgs.length) }, '下一张 ›'),
          )
        : null,
    );
  } else if (parsed.mode === 'multi' && parsed.slides.showcase) {
    heroContent = el(
      'div',
      { className: 'awwwards-hero-frame' },
      el(
        'div',
        { className: 'scaled-stage scaled-stage-hero', 'data-base-w': '1024' },
        el('iframe', {
          className: 'scaled-stage-iframe',
          sandbox: '',
          title: `${zh.subtitle} 整页样张`,
          srcdoc: wrapSandboxSlide(parsed.slides.showcase, tokens, parsed.headCss, mode),
        }),
      ),
    );
  } else if (parsed.mode === 'legacy' && parsed.fullHtml) {
    heroContent = el(
      'div',
      { className: 'awwwards-hero-frame' },
      el('iframe', { className: 'specimen-frame', sandbox: '', title: `${zh.subtitle} 整页样张`, srcdoc: parsed.fullHtml }),
    );
  } else {
    heroContent = el(
      'div',
      {
        className: 'awwwards-typo-poster',
        style: { backgroundColor: bgHex, color: textHex, borderColor: borderHex },
      },
      el('div', { style: { fontFamily: displayFont, fontSize: '42px', fontWeight: '800', lineHeight: '1.1' } }, zh.subtitle),
      el('span', { style: { padding: '8px 16px', backgroundColor: accentHex, color: accentInkHex, borderRadius: radiusVal, fontWeight: '700' } }, '主要动作'),
    );
  }

  // 3. Awwwards Elements 2-Column Visual Highlights (Real Sub-Scenes + 3-word captions only)
  const elementsSection = (parsed.mode === 'multi' && (parsed.slides.workbench || parsed.slides.mobile))
    ? el(
        'section',
        { className: 'awwwards-section' },
        el('div', { className: 'section-kicker-row' }, el('span', { className: 'tile-kicker' }, 'ELEMENTS'), el('h3', { className: 'group-title' }, '切面实景')),
        el(
          'div',
          { className: 'elements-two-col' },
          parsed.slides.workbench
            ? el(
                'figure',
                { className: 'element-figure' },
                el(
                  'div',
                  { className: 'element-frame' },
                  el(
                    'div',
                    { className: 'scaled-stage scaled-stage-element', 'data-base-w': '760' },
                    el('iframe', {
                      className: 'scaled-stage-iframe-el',
                      sandbox: '',
                      title: '局部与交互切面',
                      srcdoc: wrapSandboxSlide(parsed.slides.workbench, tokens, parsed.headCss, mode),
                    }),
                  ),
                ),
                el('figcaption', { className: 'element-caption' }, '组件与交互切面'),
              )
            : null,
          parsed.slides.mobile
            ? el(
                'figure',
                { className: 'element-figure' },
                el(
                  'div',
                  { className: 'element-frame element-frame-mobile' },
                  el(
                    'div',
                    { className: 'scaled-stage scaled-stage-mobile', 'data-base-w': '410' },
                    el('iframe', {
                      className: 'scaled-stage-iframe-mobile',
                      sandbox: '',
                      title: '移动端窄屏实景',
                      srcdoc: wrapSandboxSlide(parsed.slides.mobile, tokens, parsed.headCss, mode),
                    }),
                  ),
                ),
                el('figcaption', { className: 'element-caption' }, '390px 移动端实景'),
              )
            : null,
        ),
      )
    : null;

  // 4. Awwwards Oversized Color + Typography Blocks ("Aa" rendered inside color swatches)
  const paletteBlocks = [
    { role: '60% 主底色', bg: bgHex, fg: textHex, hex: tokens['--ui-bg'] },
    { role: '30% 层次面', bg: mutedHex, fg: textHex, hex: tokens['--ui-surface-muted'] || tokens['--ui-surface'] },
    { role: '卡片与正文', bg: surfaceHex, fg: textHex, hex: tokens['--ui-surface'] },
    { role: '10% 强调色', bg: accentHex, fg: accentInkHex, hex: tokens['--ui-accent'] },
  ].filter((item) => isSafeColor(item.hex || item.bg));

  const swatchStr = paletteBlocks.map((b) => `${b.role}:${b.hex || b.bg}`).join(', ');
  const colorTypeSection = el(
    'section',
    { className: 'awwwards-section' },
    el(
      'div',
      { className: 'card-head-row' },
      el('div', { className: 'section-kicker-row' }, el('span', { className: 'tile-kicker' }, 'COLOR & TYPE'), el('h3', { className: 'group-title' }, '色彩与字体')),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline btn-compact',
          onClick: () => deliverAction(`请参考「${zh.subtitle}」配色与字体方案（${swatchStr}）设计当前界面。`, `${zh.subtitle} 配色参考`, actions),
        },
        '发给助手参考',
      ),
    ),
    el(
      'div',
      { className: 'awwwards-palette-grid' },
      ...paletteBlocks.map((b) =>
        el(
          'div',
          {
            className: 'awwwards-swatch-card',
            style: {
              backgroundColor: b.bg,
              color: b.fg,
              borderColor: borderHex,
              borderRadius: radiusVal,
            },
          },
          el('div', { className: 'awwwards-aa', style: { fontFamily: displayFont } }, 'Aa'),
          el(
            'div',
            { className: 'awwwards-swatch-meta' },
            el('span', { className: 'awwwards-swatch-role' }, b.role),
            el('span', { className: 'awwwards-swatch-hex' }, String(b.hex || b.bg).toUpperCase()),
          ),
        ),
      ),
    ),
  );

  // 5. Awwwards 1-Sentence Lead Description & Sparse Pill Row
  const catTags = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
  const allPills = [...catTags, ...customTags];
  const leadSection = el(
    'section',
    { className: 'awwwards-lead-section' },
    el('p', { className: 'awwwards-lead-quote' }, zh.summary),
    allPills.length
      ? el('div', { className: 'chip-row' }, ...allPills.map((t) => el('span', { className: 'chip' }, t)))
      : null,
  );

  return el(
    'section',
    { className: 'stack-view detail-canvas' },
    topBar,
    infoDrawer,
    heroContent,
    elementsSection,
    colorTypeSection,
    leadSection,
  );
}

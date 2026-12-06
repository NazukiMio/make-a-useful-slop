import { isSafeColor, parseSpecimenSlides } from '../../../core/validators.js';
import { CATEGORY_LABELS } from '../../../core/store.js';
import { localizePack } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';

function wrapSandboxSlide(innerHtml, cssVars = {}) {
  const varsStr = Object.entries(cssVars)
    .map(([k, v]) => `${k}:${String(v).replace(/[<>]/g, '')};`)
    .join('');
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>:root{${varsStr}}body{margin:0;padding:14px;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:var(--ui-bg,#f6f4ec);color:var(--ui-text,#141413)}*{box-sizing:border-box}</style></head><body>${innerHtml}</body></html>`;
}

function buildTokenVarsStyle(pack, mode) {
  const tokens = mode === 'dark' ? (pack.tokens?.dark || {}) : (pack.tokens?.light || {});
  return {
    backgroundColor: safeSwatch(tokens['--ui-bg'], mode === 'dark' ? '#111110' : '#f6f4ec'),
    color: safeSwatch(tokens['--ui-text'], mode === 'dark' ? '#f6f4ec' : '#141413'),
    borderColor: safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#3a3832' : '#141413'),
  };
}

function buildShowcasePreview(pack, zh, mode) {
  const tokens = mode === 'dark' ? (pack.tokens?.dark || pack.tokens?.light || {}) : (pack.tokens?.light || {});
  const stageStyle = buildTokenVarsStyle(pack, mode);
  const surfaceBg = safeSwatch(tokens['--ui-surface'], mode === 'dark' ? '#1b1b18' : '#ffffff');
  const mutedBg = safeSwatch(tokens['--ui-surface-muted'], mode === 'dark' ? '#262520' : '#ebe6d7');
  const borderCol = safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#3a3832' : '#141413');
  const textMuted = safeSwatch(tokens['--ui-text-muted'], mode === 'dark' ? '#beb8a6' : '#4b4942');
  const accentBg = safeSwatch(tokens['--ui-accent'], mode === 'dark' ? '#c8f135' : '#d9381e');
  const accentInk = safeSwatch(tokens['--ui-accent-contrast'], mode === 'dark' ? '#111110' : '#fffdf7');
  const arch = pack.layout_archetype || 'compact-workbench';

  if (arch === 'single-column-ledger') {
    return el(
      'div',
      { className: 'specimen-stage', style: stageStyle },
      el(
        'div',
        { className: 'mock-topbar', style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: `1.5px solid ${borderCol}`, paddingBottom: '8px' } },
        el('strong', { style: { fontSize: '15px' } }, `${zh.subtitle} · 阅读与单据工作区`),
        el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk } }, '+ 记一笔'),
      ),
      el(
        'div',
        { className: 'mock-hero-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
        el('div', { className: 'card-head-row' }, el('span', { style: { fontWeight: '700' } }, '2026-12 收支流水单据'), el('span', { style: { color: textMuted, fontSize: '12px' } }, '共 4 笔 · 结余 ¥1,840')),
        el('div', { className: 'rule-row', style: { backgroundColor: stageStyle.backgroundColor, borderColor: borderCol } }, el('span', {}, '云服务月租（自动续费）'), el('strong', { className: 'trio-num' }, '- ¥128.00')),
        el('div', { className: 'rule-row', style: { backgroundColor: stageStyle.backgroundColor, borderColor: borderCol } }, el('span', {}, '字体授权与纸张印刷样本'), el('strong', { className: 'trio-num' }, '- ¥360.00')),
        el('div', { className: 'rule-row', style: { backgroundColor: stageStyle.backgroundColor, borderColor: borderCol } }, el('span', {}, '项目设计尾款到账'), el('strong', { className: 'trio-num' }, '+ ¥2,328.00')),
      ),
      el('p', { style: { margin: 0, color: textMuted, fontSize: '12px' } }, zh.rationale || '暖底宽边距降低长看疲劳，朱红只留给最重要的记账提交动作。'),
    );
  }
  if (arch === 'compact-workbench') {
    return el(
      'div',
      { className: 'specimen-stage', style: stageStyle },
      el(
        'div',
        { className: 'mock-showcase-split' },
        el(
          'div',
          { className: 'mock-side-card', style: { backgroundColor: mutedBg, borderColor: borderCol } },
          el('strong', {}, '快捷筛选'),
          el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk } }, '全部任务 (18)'),
          el('span', { className: 'mock-input', style: { borderColor: borderCol, backgroundColor: surfaceBg } }, '待核对 (4)'),
        ),
        el(
          'div',
          { className: 'mock-hero-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
          el('strong', { className: 'trio-num' }, '今日完成率 94.2%'),
          el('p', { style: { margin: 0, color: textMuted } }, '高密度仪表盘行结构，重点操作高对比度标出。'),
          el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk, alignSelf: 'flex-start' } }, '导出报表'),
        ),
      ),
    );
  }
  return el(
    'div',
    { className: 'specimen-stage', style: stageStyle },
    el(
      'div',
      { className: 'mock-showcase-split' },
      el(
        'div',
        { className: 'mock-hero-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
        el('div', { className: 'type-display' }, `${zh.subtitle}`),
        el('p', { className: 'type-body', style: { color: textMuted, margin: 0 } }, zh.summary),
        el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk, alignSelf: 'flex-start' } }, '立即开始'),
      ),
      el(
        'div',
        { className: 'mock-side-card', style: { backgroundColor: mutedBg, borderColor: borderCol } },
        el('div', { className: 'trio-num' }, '60 / 30 / 10'),
        el('p', { style: { margin: 0, color: textMuted } }, zh.tensionHint || zh.rationale || '主底色保持耐看，强调色只锁在核心动作。'),
      ),
    ),
  );
}

export function renderStyleDetailView(state, actions) {
  const pack = state.selectedPack;
  if (!pack) {
    return el(
      'section',
      { className: 'panel-box empty-state' },
      el('p', {}, '还没有选定风格方案，请先从「前端风格」挑选一套。'),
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
  const stageStyle = buildTokenVarsStyle(pack, mode);
  const surfaceBg = safeSwatch(tokens['--ui-surface'], mode === 'dark' ? '#1b1b18' : '#ffffff');
  const mutedBg = safeSwatch(tokens['--ui-surface-muted'], mode === 'dark' ? '#262520' : '#ebe6d7');
  const borderCol = safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#3a3832' : '#141413');
  const textMuted = safeSwatch(tokens['--ui-text-muted'], mode === 'dark' ? '#beb8a6' : '#4b4942');
  const accentBg = safeSwatch(tokens['--ui-accent'], mode === 'dark' ? '#c8f135' : '#d9381e');
  const accentInk = safeSwatch(tokens['--ui-accent-contrast'], mode === 'dark' ? '#111110' : '#fffdf7');
  const isDraftSelected = state.draftPackIds.includes(packKey) || (pack.source === 'builtin' && state.draftPackIds.includes(pack.id));

  // Build real visual slides dynamically (screenshots first, then live showcase / controls / 390px mobile)
  const slides = [];
  for (let i = 0; i < (pack.preview_images || []).length; i += 1) {
    const imgSrc = pack.preview_images[i];
    slides.push({
      key: `img-${i}`,
      title: `参考截图 ${i + 1}`,
      render: () => el('img', { className: 'slider-img', src: imgSrc, alt: `${zh.subtitle} 参考图 ${i + 1}` }),
    });
  }
  slides.push({
    key: 'showcase',
    title: '整页',
    render: () => {
      if (parsed.mode === 'multi' && parsed.slides.showcase) {
        return el('iframe', { className: 'specimen-frame', sandbox: '', title: `${pack.name} 整页样张`, srcdoc: wrapSandboxSlide(parsed.slides.showcase, tokens) });
      }
      if (parsed.mode === 'legacy' && parsed.fullHtml) {
        return el('iframe', { className: 'specimen-frame', sandbox: '', title: `${pack.name} 整页样张`, srcdoc: parsed.fullHtml });
      }
      return buildShowcasePreview(pack, zh, mode);
    },
  });
  slides.push({
    key: 'controls',
    title: '控件',
    render: () => {
      if (parsed.mode === 'multi' && parsed.slides.workbench) {
        return el('iframe', { className: 'specimen-frame', sandbox: '', title: `${pack.name} 控件样张`, srcdoc: wrapSandboxSlide(parsed.slides.workbench, tokens) });
      }
      return el(
        'div',
        { className: 'specimen-stage', style: stageStyle },
        el(
          'div',
          { className: 'mock-workbench', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
          el('div', { className: 'mock-field' }, el('label', {}, '输入示例'), el('div', { className: 'mock-input', style: { borderColor: borderCol, backgroundColor: stageStyle.backgroundColor } }, '已填内容示例')),
          el('div', { className: 'mock-error', style: { borderColor: accentBg } }, '校验出错时不清空输入，并在按钮旁给出明确改法。'),
          el(
            'div',
            { className: 'mock-btn-row' },
            el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk } }, '确认提交'),
            el('span', { className: 'mock-btn', style: { border: `1.5px solid ${borderCol}` } }, '次要取消'),
          ),
        ),
      );
    },
  });
  slides.push({
    key: 'mobile',
    title: '窄屏',
    render: () => {
      if (parsed.mode === 'multi' && parsed.slides.mobile) {
        return el('iframe', { className: 'specimen-frame-390', sandbox: '', title: `${pack.name} 手机窄屏样张`, srcdoc: wrapSandboxSlide(parsed.slides.mobile, tokens) });
      }
      return el(
        'div',
        { style: { display: 'flex', justifyContent: 'center' } },
        el(
          'div',
          { className: 'phone-390-box', style: stageStyle },
          el('div', { className: 'phone-bar', style: { borderColor: borderCol } }, `${zh.subtitle} · 390px 首屏`),
          el('div', { className: 'phone-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } }, el('strong', {}, '核心摘要与首选操作'), el('p', { style: { color: textMuted, margin: '4px 0 0' } }, '次要筛选与导出默认收起，保证首屏直接可用。')),
          el('div', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk, textAlign: 'center' } }, '立即开始'),
        ),
      );
    },
  });

  const slideIdx = Math.max(0, Math.min(slides.length - 1, state.slideIndex || 0));
  const currentSlide = slides[slideIdx];

  const topBar = el(
    'div',
    { className: 'panel-box deck-header' },
    el(
      'div',
      { className: 'deck-header-left' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('styles') }, '← 返回前端风格'),
      el('h2', { className: 'deck-title' }, zh.subtitle),
      el('span', { className: 'badge' }, pack.source === 'personal' ? '个人收藏' : '官方内置'),
    ),
    el(
      'div',
      { className: 'deck-header-actions' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: () => actions.setSpecimenTheme(mode === 'dark' ? 'light' : 'dark'),
        },
        mode === 'dark' ? '样张切换：当前暗色' : '样张切换：当前亮色',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${isDraftSelected ? 'btn-ink' : 'btn-accent'}`,
          onClick: () => actions.toggleDraftPack(packKey),
        },
        isDraftSelected ? '已选入对比' : '选入本次对比',
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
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
                el('button', { type: 'button', className: 'btn btn-danger', onClick: () => actions.deletePersonalPack(pack.id) }, '确认永久删除'),
                el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.setConfirmDeletePack('') }, '取消'),
              )
            : el('button', { type: 'button', className: 'btn btn-danger', onClick: () => actions.setConfirmDeletePack(packKey) }, '删除'))
        : null,
    ),
  );

  // Hero Visual Slider (Show, Don't Essay)
  const heroSlider = el(
    'div',
    { className: 'slider-viewport', 'data-slide-count': String(slides.length) },
    el(
      'div',
      { className: 'slider-toolbar' },
      el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(-1, slides.length) }, '‹ 上一张'),
      el(
        'div',
        { className: 'slider-dots', role: 'tablist', 'aria-label': '视觉预览切换' },
        ...slides.map((s, idx) =>
          el(
            'button',
            {
              type: 'button',
              role: 'tab',
              'aria-selected': idx === slideIdx ? 'true' : 'false',
              className: `slider-dot ${idx === slideIdx ? 'active' : ''}`,
              onClick: () => actions.setSlideIndex(idx, slides.length),
            },
            `${idx + 1}/${slides.length} · ${s.title}`,
          ),
        ),
      ),
      el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(1, slides.length) }, '下一张 ›'),
    ),
    el('div', { className: 'slider-stage-body' }, currentSlide.render()),
  );

  // Compact 2-Column Visual Spec Strip (Palette/Type Left + Summary/Custom Tags Right)
  const swatchEntries = [
    ['主背景', tokens['--ui-bg']],
    ['卡片面', tokens['--ui-surface']],
    ['边框色', tokens['--ui-border']],
    ['强调色', tokens['--ui-accent']],
    ['主文字', tokens['--ui-text']],
  ].filter(([, val]) => isSafeColor(val));

  const leftSpecCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el('div', { className: 'card-head-row' }, el('h3', { className: 'group-title' }, '配色比例与字阶'), el('span', { className: 'badge' }, mode === 'dark' ? '暗色版' : '亮色版')),
    el(
      'div',
      { className: 'ratio-bar-lg' },
      el('div', { className: 'ratio-seg r60', style: { backgroundColor: stageStyle.backgroundColor, color: stageStyle.color, borderColor: borderCol } }, '60% 背景'),
      el('div', { className: 'ratio-seg r30', style: { backgroundColor: mutedBg, color: stageStyle.color, borderColor: borderCol } }, '30% 层次'),
      el('div', { className: 'ratio-seg r10', style: { backgroundColor: accentBg, color: accentInk } }, '10%'),
    ),
    el(
      'div',
      { className: 'chip-row' },
      ...swatchEntries.map(([label, hex]) =>
        el(
          'span',
          { className: 'chip', style: { backgroundColor: surfaceBg, color: stageStyle.color, borderColor: borderCol } },
          el('span', { className: 'swatch-dot', style: { backgroundColor: safeSwatch(hex, surfaceBg) } }),
          el('span', {}, `${label} ${hex}`),
        ),
      ),
    ),
    el(
      'button',
      {
        type: 'button',
        className: 'btn btn-outline btn-compact',
        style: { alignSelf: 'flex-start' },
        onClick: () =>
          deliverAction(
            `请参考「${zh.subtitle}」配色方案（${swatchEntries.map(([l, h]) => `${l}:${h}`).join(', ')}）来设计当前界面。`,
            `${zh.subtitle} 配色参考`,
            actions,
          ),
      },
      '把这套配色发给助手',
    ),
    el(
      'div',
      { className: 'type-scale-demo', style: { borderColor: borderCol, backgroundColor: surfaceBg, color: stageStyle.color } },
      el('span', { className: 'type-display' }, 'Aa 标题清晰有力'),
      el('span', { className: 'type-body', style: { color: textMuted } }, `正文说明易读顺眼 · 等宽数字 `),
      el('span', { className: 'trio-num', style: { fontWeight: '800' } }, '01,234.56'),
    ),
  );

  const customTags = pack.tags?.custom || [];
  let newTagInputEl;
  const rightMetaCard = el(
    'article',
    { className: 'panel-box editorial-block' },
    el('h3', { className: 'group-title' }, '风格速览与标签'),
    el('p', { className: 'card-summary' }, zh.summary),
    el('p', { style: { margin: 0, fontSize: '13px' } }, `适用场景：${(pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c).join('、') || '通用界面'}`),
    zh.notFor.length ? el('p', { className: 'not-for-note' }, `慎用场景：${zh.notFor.join('、')}`) : null,
    el(
      'div',
      { className: 'trait-section' },
      el('strong', {}, '自定义标签（会自动加入风格筛选）'),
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
          : [el('span', { className: 'help-note' }, pack.source === 'personal' ? '暂无自定义标签' : '官方预设支持导出存为个人风格后打标签')]),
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
                    actions.reportValidationError('请先填写要添加的标签名。');
                    return;
                  }
                  actions.updatePackTags(pack.id, [...customTags, tagVal]);
                },
              },
              '+ 添加标签',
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
            '收藏为个人风格并自由打标签',
          ),
    ),
  );

  const tokenRows = Object.entries(tokens);
  const fullSpecsDrawer = el(
    'details',
    { className: 'panel-box disclosure-box' },
    el('summary', { className: 'disclosure-summary' }, '展开完整设计规范与开发变量'),
    el(
      'div',
      { className: 'disclosure-body' },
      el('p', { className: 'help-note' }, `文案口径：${zh.copyVoice}`),
      zh.antiSlop.length ? el('ul', { className: 'plain-list' }, ...zh.antiSlop.map((a) => el('li', {}, a))) : null,
      detail.design_md ? el('pre', { className: 'design-md-pre' }, detail.design_md) : null,
      tokenRows.length
        ? el(
            'div',
            { className: 'token-grid' },
            ...tokenRows.map(([k, v]) => el('div', { className: 'mono-sm' }, `${k}: ${v}`)),
          )
        : null,
    ),
  );

  return el(
    'section',
    { className: 'stack-view' },
    topBar,
    heroSlider,
    el('div', { className: 'spec-two-col' }, leftSpecCard, rightMetaCard),
    fullSpecsDrawer,
  );
}

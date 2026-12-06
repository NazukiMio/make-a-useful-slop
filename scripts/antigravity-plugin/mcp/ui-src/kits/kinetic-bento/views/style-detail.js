import { isSafeColor, parseSpecimenSlides } from '../../../core/validators.js';
import { CATEGORY_LABELS } from '../../../core/store.js';
import { localizePack } from '../copy-zh.js';
import { el, safeSwatch } from '../dom.js';

const SLIDES = [
  { key: 'overview', title: '1/4 · 整体画面与配色' },
  { key: 'workbench', title: '2/4 · 表单与交互态' },
  { key: 'mobile', title: '3/4 · 窄屏与适用范围' },
  { key: 'tokens', title: '4/4 · 色彩与参考参数' },
];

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
    borderColor: safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#e8e3d3' : '#141413'),
  };
}

export function renderStyleDetailView(state, actions) {
  const pack = state.selectedPack;
  if (!pack) {
    return el(
      'section',
      { className: 'panel-box empty-state' },
      el('p', {}, '还没有选定风格方案，请先从风格库挑选一套。'),
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.navigate('styles') }, '返回风格库'),
    );
  }

  const zh = localizePack(pack);
  const packKey = state.selectedPackKey || `${pack.source || 'builtin'}:${pack.id}`;
  const detail = state.packDetails[packKey] || state.packDetails[pack.id] || { design_md: '', specimen_html: '' };
  const parsed = parseSpecimenSlides(detail.specimen_html);
  // Isolated specimen theme: NEVER mutates global shell previewTheme
  const mode = state.specimenTheme || 'light';
  const tokens = mode === 'dark' ? (pack.tokens?.dark || pack.tokens?.light || {}) : (pack.tokens?.light || {});
  const slideIdx = Math.max(0, Math.min(3, state.slideIndex || 0));
  const activeSlide = SLIDES[slideIdx];
  const isDraftSelected = state.draftPackIds.includes(packKey) || (pack.source === 'builtin' && state.draftPackIds.includes(pack.id));

  const topBar = el(
    'div',
    { className: 'panel-box deck-header' },
    el(
      'div',
      { className: 'deck-header-left' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('styles') }, '← 返回风格库'),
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
            await actions.exportPackBundle(pack.id, pack.source);
            actions.navigate('styles', '', { openDrawer: 'bundleDrawer' });
          },
        },
        '导出风格档案',
      ),
      pack.source === 'personal'
        ? (state.confirmDeletePackId === packKey
            ? el(
                'div',
                { className: 'btn-row' },
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-danger',
                    onClick: () => actions.deletePersonalPack(pack.id),
                  },
                  '确认永久删除',
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline',
                    onClick: () => actions.setConfirmDeletePack(''),
                  },
                  '取消',
                ),
              )
            : el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-danger',
                  onClick: () => actions.setConfirmDeletePack(packKey),
                },
                '删除个人风格',
              ))
        : null,
    ),
  );

  const slideNav = el(
    'div',
    { className: 'deck-nav', role: 'tablist', 'aria-label': '风格切面预览' },
    el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(-1), 'aria-label': '上一页切面' }, '‹ 上一页'),
    ...SLIDES.map((s, idx) =>
      el(
        'button',
        {
          type: 'button',
          role: 'tab',
          'aria-selected': idx === slideIdx ? 'true' : 'false',
          className: `filter-chip ${idx === slideIdx ? 'active' : ''}`,
          onClick: () => actions.setSlideIndex(idx),
        },
        s.title,
      ),
    ),
    el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(1), 'aria-label': '下一页切面' }, '下一页 ›'),
  );

  const stageStyle = buildTokenVarsStyle(pack, mode);
  const surfaceBg = safeSwatch(tokens['--ui-surface'], mode === 'dark' ? '#1b1b18' : '#ffffff');
  const mutedBg = safeSwatch(tokens['--ui-surface-muted'], mode === 'dark' ? '#262520' : '#ebe6d7');
  const borderCol = safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#e8e3d3' : '#141413');
  const textMuted = safeSwatch(tokens['--ui-text-muted'], mode === 'dark' ? '#beb8a6' : '#4b4942');
  const accentBg = safeSwatch(tokens['--ui-accent'], mode === 'dark' ? '#c8f135' : '#d9381e');
  const accentInk = safeSwatch(tokens['--ui-accent-contrast'], mode === 'dark' ? '#111110' : '#fffdf7');

  let slideBody;
  if (activeSlide.key === 'overview') {
    if (parsed.mode === 'multi' && parsed.slides.showcase) {
      slideBody = el('iframe', {
        className: 'specimen-frame',
        sandbox: '',
        title: `${pack.name} 整体界面切面`,
        srcdoc: wrapSandboxSlide(parsed.slides.showcase, tokens),
      });
    } else if (parsed.mode === 'legacy' && parsed.fullHtml) {
      slideBody = el('iframe', {
        className: 'specimen-frame',
        sandbox: '',
        title: `${pack.name} 整页样张`,
        srcdoc: parsed.fullHtml,
      });
    } else {
      slideBody = el(
        'div',
        { className: 'specimen-stage', style: stageStyle },
        el('h3', { className: 'stage-heading' }, `${pack.name} · 画面质感与色彩比例`),
        el(
          'div',
          { className: 'mock-showcase-split' },
          el(
            'div',
            { className: 'mock-hero-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
            el('div', { className: 'type-display' }, `${zh.subtitle} · 大标题示例`),
            el('p', { className: 'type-body' }, zh.summary),
            el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk, alignSelf: 'flex-start' } }, '主要动作按钮'),
          ),
          el(
            'div',
            { className: 'mock-side-card', style: { backgroundColor: mutedBg, borderColor: borderCol } },
            el('strong', {}, '为什么这样配色'),
            el('p', { style: { margin: 0, color: textMuted } }, zh.rationale || '主底色占 60% 保持耐看，次级面板 30% 拉开层次，强调色控制在 10% 以内。'),
            el('span', { className: 'chip', style: { backgroundColor: surfaceBg, borderColor: borderCol, color: stageStyle.color } }, zh.tensionHint || zh.copyVoice),
          ),
        ),
        el(
          'div',
          { className: 'ratio-bar-lg' },
          el('div', { className: 'ratio-seg r60', style: { backgroundColor: stageStyle.backgroundColor, color: stageStyle.color, borderColor: borderCol } }, '60% 主背景'),
          el('div', { className: 'ratio-seg r30', style: { backgroundColor: mutedBg, color: stageStyle.color, borderColor: borderCol } }, '30% 卡片层次'),
          el('div', { className: 'ratio-seg r10', style: { backgroundColor: accentBg, color: accentInk } }, '10% 重点动作'),
        ),
      );
    }
  } else if (activeSlide.key === 'workbench') {
    if (parsed.mode === 'multi' && parsed.slides.workbench) {
      slideBody = el('iframe', {
        className: 'specimen-frame',
        sandbox: '',
        title: `${pack.name} 表单与工作台样张`,
        srcdoc: wrapSandboxSlide(parsed.slides.workbench, tokens),
      });
    } else {
      slideBody = el(
        'div',
        { className: 'specimen-stage', style: stageStyle },
        el('h3', { className: 'stage-heading' }, '日常列表、输入框与报错提示样式'),
        el(
          'div',
          { className: 'mock-workbench', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
          el('div', { className: 'mock-field' }, el('label', {}, '项目名称'), el('div', { className: 'mock-input', style: { borderColor: borderCol, backgroundColor: stageStyle.backgroundColor } }, '个人记账工具')),
          el('div', { className: 'mock-error', style: { borderColor: accentBg } }, '校验提示：输入出错时保留已填内容，只在附近明确说明怎么改。'),
          el(
            'div',
            { className: 'mock-btn-row' },
            el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk } }, '保存设定'),
            el('span', { className: 'mock-btn', style: { border: `1.5px solid ${borderCol}` } }, '取消'),
          ),
        ),
      );
    }
  } else if (activeSlide.key === 'mobile') {
    const mobileContent = parsed.mode === 'multi' && parsed.slides.mobile
      ? el('iframe', {
          className: 'specimen-frame-390',
          sandbox: '',
          title: `${pack.name} 390px 窄屏样张`,
          srcdoc: wrapSandboxSlide(parsed.slides.mobile, tokens),
        })
      : el(
          'div',
          { className: 'phone-390-box', style: stageStyle },
          el('div', { className: 'phone-bar', style: { borderColor: borderCol } }, `${pack.name} · 手机/窄侧栏首屏`),
          el('div', { className: 'phone-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } }, el('strong', {}, '核心状态与主要操作优先可见'), el('p', { style: { color: textMuted, margin: '4px 0 0' } }, '次要配置默认收起，保证窄屏幕打开就能直接办事。')),
          el('div', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk, textAlign: 'center' } }, '立即开始'),
        );

    slideBody = el(
      'div',
      { className: 'mobile-audit-split' },
      el('div', { className: 'mobile-preview-col' }, mobileContent),
      el(
        'div',
        { className: 'panel-box mobile-meta-col' },
        el('h3', { className: 'group-title' }, '适用范围与避坑清单'),
        el('p', {}, `适合用来做：${(pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c).join('、') || '通用界面'}`),
        el('p', {}, `不建议用于：${zh.notFor.join('、') || '暂无特别限制'}`),
        el('p', {}, `文案口径：${zh.copyVoice}`),
        zh.antiSlop.length ? el('ul', { className: 'plain-list' }, ...zh.antiSlop.map((a) => el('li', {}, a))) : null,
        detail.design_md
          ? el(
              'details',
              { className: 'disclosure-inline' },
              el('summary', {}, '查看完整设计规格文本'),
              el('pre', { className: 'design-md-pre' }, detail.design_md),
            )
          : null,
      ),
    );
  } else {
    const friendlyColors = [
      ['主背景底色', tokens['--ui-bg']],
      ['卡片底色', tokens['--ui-surface']],
      ['边框主色', tokens['--ui-border']],
      ['主动作强调色', tokens['--ui-accent']],
      ['正文文字颜色', tokens['--ui-text']],
    ].filter(([, val]) => isSafeColor(val));
    const tokenRows = Object.entries(tokens);
    slideBody = el(
      'div',
      { className: 'specimen-stage', style: stageStyle },
      el('h3', { className: 'stage-heading' }, '这套风格的核心配色（无需记代码）'),
      el(
        'div',
        { className: 'token-grid' },
        ...friendlyColors.map(([label, val]) =>
          el(
            'div',
            { className: 'token-chip', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
            el('span', { className: 'swatch-dot', style: { backgroundColor: safeSwatch(val, surfaceBg) } }),
            el('span', {}, `${label} · ${val}`),
          ),
        ),
      ),
      el(
        'details',
        { className: 'disclosure-inline' },
        el('summary', {}, '展开给开发对齐的技术变量明细'),
        el(
          'div',
          { className: 'token-grid', style: { marginTop: '8px' } },
          ...tokenRows.map(([k, v]) =>
            el(
              'div',
              { className: 'token-chip', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
              isSafeColor(v)
                ? el('span', { className: 'swatch-dot', style: { backgroundColor: safeSwatch(v, surfaceBg) } })
                : el('span', { className: 'badge' }, '参数'),
              el('code', {}, `${k}: ${v}`),
            ),
          ),
        ),
      ),
    );
  }

  return el('section', { className: 'stack-view' }, topBar, slideNav, el('div', { className: 'deck-stage-wrap' }, slideBody));
}

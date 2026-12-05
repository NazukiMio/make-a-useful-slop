import { parseSpecimenSlides } from '../../../core/validators.js';
import { CATEGORY_LABELS } from '../../../core/store.js';
import { el, safeSwatch } from '../dom.js';

const SLIDES = [
  { key: 'tokens', title: '1/4 · 色盘占比与字阶' },
  { key: 'workbench', title: '2/4 · 工作台与表单态' },
  { key: 'showcase', title: '3/4 · 展示与视觉锚点' },
  { key: 'mobile', title: '4/4 · 390px 窄屏与禁忌清单' },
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
      el('p', {}, '未选择风格档案，请先从风格库挑选一套。'),
      el('button', { type: 'button', className: 'btn btn-ink', onClick: () => actions.navigate('styles') }, '返回风格库'),
    );
  }

  const detail = state.packDetails[pack.id] || { design_md: '', specimen_html: '' };
  const parsed = parseSpecimenSlides(detail.specimen_html);
  const mode = state.previewTheme;
  const tokens = mode === 'dark' ? (pack.tokens?.dark || pack.tokens?.light || {}) : (pack.tokens?.light || {});
  const slideIdx = Math.max(0, Math.min(3, state.slideIndex || 0));
  const activeSlide = SLIDES[slideIdx];
  const isDraftSelected = state.draftPackIds.includes(pack.id);

  const topBar = el(
    'div',
    { className: 'panel-box deck-header' },
    el(
      'div',
      { className: 'deck-header-left' },
      el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.navigate('styles') }, '← 返回风格库'),
      el('h2', { className: 'deck-title' }, pack.name),
      el('span', { className: 'badge' }, `${pack.source === 'personal' ? '个人收藏' : '内置原型'} · ${pack.layout_archetype || 'custom'}`),
    ),
    el(
      'div',
      { className: 'deck-header-actions' },
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: () => actions.setPreviewTheme(mode === 'dark' ? 'light' : 'dark'),
        },
        mode === 'dark' ? '预览切换：暗色' : '预览切换：亮色',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${isDraftSelected ? 'btn-ink' : 'btn-accent'}`,
          onClick: () => actions.toggleDraftPack(pack.id),
        },
        isDraftSelected ? '已选入抽卡' : '选入本次抽卡',
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-outline',
          onClick: async () => {
            await actions.exportPackBundle(pack.id, pack.source);
            actions.navigate('styles');
          },
        },
        '导出 JSON',
      ),
      pack.source === 'personal'
        ? (state.confirmDeletePackId === pack.id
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
                  onClick: () => actions.setConfirmDeletePack(pack.id),
                },
                '删除个人档案',
              ))
        : null,
    ),
  );

  const slideNav = el(
    'div',
    { className: 'deck-nav', role: 'tablist', 'aria-label': '风格切面幻灯片' },
    el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.stepSlide(-1), 'aria-label': '上一页切面' }, '‹ 上一页'),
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
    el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.stepSlide(1), 'aria-label': '下一页切面' }, '下一页 ›'),
  );

  const stageStyle = buildTokenVarsStyle(pack, mode);
  const surfaceBg = safeSwatch(tokens['--ui-surface'], mode === 'dark' ? '#1b1b18' : '#ffffff');
  const mutedBg = safeSwatch(tokens['--ui-surface-muted'], mode === 'dark' ? '#262520' : '#ebe6d7');
  const borderCol = safeSwatch(tokens['--ui-border'], mode === 'dark' ? '#e8e3d3' : '#141413');
  const textMuted = safeSwatch(tokens['--ui-text-muted'], mode === 'dark' ? '#beb8a6' : '#4b4942');
  const accentBg = safeSwatch(tokens['--ui-accent'], mode === 'dark' ? '#c8f135' : '#d9381e');
  const accentInk = safeSwatch(tokens['--ui-accent-contrast'], mode === 'dark' ? '#111110' : '#fffdf7');

  let slideBody;
  if (activeSlide.key === 'tokens') {
    const tokenRows = Object.entries(tokens);
    slideBody = el(
      'div',
      { className: 'specimen-stage', style: stageStyle },
      el('h3', { className: 'stage-heading' }, '60-30-10 面积配比与字阶标本'),
      el(
        'div',
        { className: 'ratio-bar-lg' },
        el('div', { className: 'ratio-seg r60', style: { backgroundColor: stageStyle.backgroundColor, color: stageStyle.color, borderColor: borderCol } }, '60% 主画布底色'),
        el('div', { className: 'ratio-seg r30', style: { backgroundColor: mutedBg, color: stageStyle.color, borderColor: borderCol } }, '30% 次表面层级'),
        el('div', { className: 'ratio-seg r10', style: { backgroundColor: accentBg, color: accentInk } }, '10% 主动作焦点'),
      ),
      el(
        'div',
        { className: 'type-scale-demo', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
        el('div', { className: 'type-display' }, `${pack.name} · 大号主标题 (28px)`),
        el('div', { className: 'type-body' }, pack.plain_summary || '正文阅读层级保持 >= 4.5:1 对比度与清晰行高。'),
        el('div', { className: 'type-meta', style: { color: textMuted } }, `元信息与辅助说明 · Density ${pack.dials?.density ?? '-'}/10 · Motion ${pack.dials?.motion ?? '-'}/10`),
      ),
      el(
        'div',
        { className: 'token-grid' },
        ...tokenRows.map(([k, v]) =>
          el(
            'div',
            { className: 'token-chip', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
            el('span', { className: 'swatch-dot', style: { backgroundColor: safeSwatch(v, surfaceBg) } }),
            el('code', {}, `${k}: ${v}`),
          ),
        ),
      ),
    );
  } else if (activeSlide.key === 'workbench') {
    if (parsed.mode === 'multi' && parsed.slides.workbench) {
      slideBody = el('iframe', {
        className: 'specimen-frame',
        sandbox: '',
        title: `${pack.name} 工作台切面标本`,
        srcdoc: wrapSandboxSlide(parsed.slides.workbench, tokens),
      });
    } else {
      slideBody = el(
        'div',
        { className: 'specimen-stage', style: stageStyle },
        el('h3', { className: 'stage-heading' }, '工作台控制件与校验态预览'),
        el(
          'div',
          { className: 'mock-workbench', style: { backgroundColor: surfaceBg, borderColor: borderCol } },
          el('div', { className: 'mock-field' }, el('label', {}, '规则名称'), el('div', { className: 'mock-input', style: { borderColor: borderCol, backgroundColor: stageStyle.backgroundColor } }, '高风险路径守护')),
          el('div', { className: 'mock-error', style: { borderColor: accentBg } }, '校验提醒：该字段不能为空，你已填写的内容仍安全保留。'),
          el(
            'div',
            { className: 'mock-btn-row' },
            el('span', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk } }, '确认保存'),
            el('span', { className: 'mock-btn', style: { border: `1.5px solid ${borderCol}` } }, '取消重填'),
          ),
        ),
      );
    }
  } else if (activeSlide.key === 'showcase') {
    if (parsed.mode === 'multi' && parsed.slides.showcase) {
      slideBody = el('iframe', {
        className: 'specimen-frame',
        sandbox: '',
        title: `${pack.name} 展示锚点标本`,
        srcdoc: wrapSandboxSlide(parsed.slides.showcase, tokens),
      });
    } else if (parsed.mode === 'legacy' && parsed.fullHtml) {
      slideBody = el('iframe', {
        className: 'specimen-frame',
        sandbox: '',
        title: `${pack.name} 活页标本`,
        srcdoc: parsed.fullHtml,
      });
    } else {
      slideBody = el(
        'div',
        { className: 'specimen-stage', style: stageStyle },
        el('h3', { className: 'stage-heading' }, '结构张力与视觉锚点预览'),
        el(
          'div',
          { className: 'mock-showcase-split' },
          el('div', { className: 'mock-hero-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } }, el('strong', { style: { fontSize: '26px' } }, '60/40 主视觉锚点'), el('p', {}, pack.tension_hint || pack.color_rationale || '保持核心区稳定，仅在视觉锚点释放表现力。')),
          el('div', { className: 'mock-side-card', style: { backgroundColor: mutedBg, borderColor: borderCol } }, el('span', { className: 'chip', style: { backgroundColor: accentBg, color: accentInk } }, pack.copy_voice || '真实数据与简明动作')),
        ),
      );
    }
  } else {
    const mobileContent = parsed.mode === 'multi' && parsed.slides.mobile
      ? el('iframe', {
          className: 'specimen-frame-390',
          sandbox: '',
          title: `${pack.name} 390px 窄屏标本`,
          srcdoc: wrapSandboxSlide(parsed.slides.mobile, tokens),
        })
      : el(
          'div',
          { className: 'phone-390-box', style: stageStyle },
          el('div', { className: 'phone-bar', style: { borderColor: borderCol } }, `${pack.name} · 390px 首屏`),
          el('div', { className: 'phone-card', style: { backgroundColor: surfaceBg, borderColor: borderCol } }, el('strong', {}, '核心状态与主操作置顶'), el('p', { style: { color: textMuted } }, '次要筛选与导入导出折叠在后，保证窄侧栏一眼可操作。')),
          el('div', { className: 'mock-btn', style: { backgroundColor: accentBg, color: accentInk, textAlign: 'center' } }, '主要动作'),
        );

    slideBody = el(
      'div',
      { className: 'mobile-audit-split' },
      el('div', { className: 'mobile-preview-col' }, mobileContent),
      el(
        'div',
        { className: 'panel-box mobile-meta-col' },
        el('h3', {}, '适用边界、文案口径与 DESIGN.md'),
        el('p', {}, `适用场景：${(pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c).join('、') || '通用'}`),
        el('p', {}, `禁用警示：${(pack.not_for || []).join('、') || '暂无特别禁忌'}`),
        el('p', {}, `文案口径：${pack.copy_voice || '平实交代事实与动作'}`),
        pack.anti_slop?.length ? el('ul', { className: 'plain-list' }, ...pack.anti_slop.map((a) => el('li', {}, a))) : null,
        detail.design_md ? el('pre', { className: 'design-md-pre' }, detail.design_md) : el('p', { className: 'help-note' }, '（内置快速原型无额外 DESIGN.md，导入或提取 4 件套后将在此完整显示）'),
      ),
    );
  }

  return el('section', { className: 'stack-view' }, topBar, slideNav, el('div', { className: 'deck-stage-wrap' }, slideBody));
}

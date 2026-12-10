import { isSafeColor, isSafeHttpsUrl, parseSpecimenSlides } from '../../../core/validators.js';
import { CATEGORY_LABELS } from '../../../core/store.js';
import { localizePack } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';
import { packKeyOf, renderSpecimenThumb } from '../specimen-thumb.js';

function wrapSandboxSlide(innerHtml, cssVars = {}, headCss = '', mode = 'light') {
  const varsStr = Object.entries(cssVars)
    .map(([k, v]) => `${k}:${String(v).replace(/[<>]/g, '')};`)
    .join('');
  const themeKey = mode === 'dark' ? 'dark' : 'light';
  return `<!DOCTYPE html><html lang="zh-CN" data-theme="${themeKey}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${headCss}\nhtml:root,html[data-theme="${themeKey}"]{${varsStr}}\nhtml,body{margin:0;padding:0;background:var(--ui-bg,#f5f4f0);color:var(--ui-text,#18181b);overflow-x:hidden;}</style></head><body>${innerHtml}</body></html>`;
}

function applyLegacyThemeMode(htmlText, mode = 'light') {
  const themeVal = mode === 'dark' ? 'dark' : 'light';
  const raw = String(htmlText || '');
  if (/<html\b[^>]*data-theme=/i.test(raw)) {
    return raw.replace(/(<html\b[^>]*data-theme=["'])[^"']*(["'])/i, `$1${themeVal}$2`);
  }
  if (/<html\b/i.test(raw)) {
    return raw.replace(/<html\b/i, `<html data-theme="${themeVal}"`);
  }
  return raw;
}

function pickToken(tokens, keys, fallback) {
  for (const k of keys) {
    const val = tokens?.[k];
    if (typeof val === 'string' && val.trim()) return val.trim();
  }
  return fallback;
}

function isSafeGradient(val) {
  if (typeof val !== 'string') return false;
  const s = val.trim();
  return /^(?:linear|radial)-gradient\(/i.test(s) && !/url\s*\(|https?:|javascript:|<|>|;/i.test(s);
}

export function renderStyleDetailView(state, actions) {
  const pack = state.selectedPack;
  if (!pack) {
    return el(
      'section',
      { className: 'empty-ledger-box' },
      el('p', { className: 'help-note' }, '请先在「前端风格」中挑选一套风格。'),
      el('button', { type: 'button', className: 'btn btn-ink', style: { alignSelf: 'flex-start' }, onClick: () => actions.navigate('styles') }, '返回前端风格'),
    );
  }

  const zh = localizePack(pack);
  const pKey = state.selectedPackKey || packKeyOf(pack);
  const detail = state.packDetails[pKey] || state.packDetails[pack.id] || { design_md: '', specimen_html: '' };
  const parsed = parseSpecimenSlides(detail.specimen_html);
  const mode = state.specimenTheme || 'light';
  const narrowPreview = Boolean(state.openDrawers?.tokensDrawer);

  const darkTokens = pack.tokens?.dark && Object.keys(pack.tokens.dark).length ? pack.tokens.dark : null;
  const lightTokens = pack.tokens?.light && Object.keys(pack.tokens.light).length ? pack.tokens.light : null;
  const tokens = mode === 'dark' ? (darkTokens || lightTokens || {}) : (lightTokens || {});

  const rawBg = pickToken(tokens, ['--ui-bg', '--bg-canvas-start'], mode === 'dark' ? '#111110' : '#f6f4ec');
  const rawBgFill = pickToken(tokens, ['--bg-canvas'], rawBg);
  const bgHex = safeSwatch(rawBg, mode === 'dark' ? '#111110' : '#f6f4ec');
  const bgFill = isSafeGradient(rawBgFill) ? rawBgFill : safeSwatch(rawBgFill, bgHex);
  const surfaceHex = safeSwatch(pickToken(tokens, ['--ui-surface', '--surface-glass', '--surface-solid-drawer'], ''), mode === 'dark' ? '#1b1b18' : '#ffffff');
  const mutedHex = safeSwatch(pickToken(tokens, ['--ui-surface-muted', '--surface-rail', '--bg-canvas-mid'], ''), mode === 'dark' ? '#262520' : '#ebe6d7');
  const borderHex = safeSwatch(pickToken(tokens, ['--ui-border', '--border-glass'], ''), mode === 'dark' ? '#3a3832' : '#d8dce3');
  const textHex = safeSwatch(pickToken(tokens, ['--ui-text', '--text-primary'], ''), mode === 'dark' ? '#f6f4ec' : '#141413');
  const accentHex = safeSwatch(pickToken(tokens, ['--ui-accent', '--accent-coral', '--accent-primary'], ''), mode === 'dark' ? '#60a5fa' : '#1d4ed8');
  const accentInkHex = safeSwatch(pickToken(tokens, ['--ui-accent-contrast', '--text-on-solid'], ''), mode === 'dark' ? '#111110' : '#ffffff');

  const isDraftSelected = state.draftPackIds.includes(pKey) || (pack.source === 'builtin' && state.draftPackIds.includes(pack.id));
  const infoOpen = Boolean(state.openDrawers?.detailInfoDrawer);
  const isRenaming = pack.source === 'personal' && state.uiDrafts?.renamingPackId === pack.id;
  const cmdPrefix = state.data.shortcut_prefix || 'maus';
  const wsName = state.data.project?.workspace_path
    ? state.data.project.workspace_path.split('/').filter(Boolean).slice(-1)[0]
    : '当前项目';
  const boardRef = pack.design_library_ref && pack.design_library_ref.location ? pack.design_library_ref : null;

  const triggerBoardSync = () => {
    if (!boardRef) return;
    const nodeNote = boardRef.node_id ? `，节点：${boardRef.node_id}` : '';
    const prompt = `/${cmdPrefix}-new-style 请从关联画板私有模板（工具：${boardRef.tool_name || boardRef.tool_id}，位置：${boardRef.location}${nodeNote}）重新读取最新变量、配色与结构规范，保持原 ID「${pack.id}」与名称「${pack.name || zh.subtitle}」不变，直接调用 save_style_pack 同步更新。`;
    deliverAction(prompt, '从画板同步风格卡', actions, {
      mode: 'quick',
      title: 'MAUS · 从画板同步风格卡',
      tags: ['maus-style'],
    });
  };

  let renameInputEl;
  const topBar = el(
    'header',
    { className: 'detail-topbar' },
    el(
      'div',
      { className: 'deck-header-left' },
      el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.navigate('styles') }, '← 返回前端风格'),
      isRenaming
        ? el(
            'div',
            { className: 'inline-add-row' },
            (renameInputEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'pack-rename-input',
              value: state.uiDrafts?.renamePackValue ?? pack.name ?? '',
              placeholder: '输入新的风格名称',
              onInput: (e) => actions.setUiDraft('renamePackValue', e.target.value),
            })),
            el(
              'button',
              {
                type: 'button',
                className: 'btn btn-primary btn-compact',
                onClick: () => {
                  const nextName = renameInputEl.value.trim();
                  if (!nextName) {
                    actions.reportValidationError('风格名称不能为空。');
                    return;
                  }
                  actions.renamePersonalPack(pack.id, nextName);
                },
              },
              '保存',
            ),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.cancelRenamePack() }, '取消'),
          )
        : [
            el('h2', { className: 'deck-title' }, zh.subtitle),
            el('span', { className: 'badge' }, pack.source === 'personal' ? '个人收藏' : '内置预设'),
            pack.source === 'personal'
              ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.startRenamePack(pack) }, '改名')
              : null,
          ],
    ),
    el(
      'div',
      { className: 'deck-header-actions' },
      boardRef
        ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: triggerBoardSync }, '从画板同步')
        : null,
      el(
        'button',
        {
          type: 'button',
          className: `btn btn-compact ${isDraftSelected ? 'btn-ink' : 'btn-outline'}`,
          onClick: () => actions.toggleDraftPack(pKey),
        },
        isDraftSelected ? '☑ 已选入对比' : '+ 加入双栏对比',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn btn-compact ${infoOpen ? 'btn-ink' : 'btn-outline'}`,
          'aria-expanded': infoOpen ? 'true' : 'false',
          onClick: () => actions.toggleDrawer('detailInfoDrawer'),
        },
        '(i) 标签与档案',
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-primary btn-compact',
          onClick: () =>
            deliverAction(
              `/${cmdPrefix} 请将「${zh.subtitle}」（${pack.id}）应用为当前项目 ${wsName} 的前端视觉风格契约。`,
              `应用 ${zh.subtitle}`,
              actions,
              { mode: 'current' },
            ),
        },
        `应用到 ${wsName}`,
      ),
    ),
  );

  // Collapsible Info & Governance Drawer
  const customTags = pack.tags?.custom || [];
  let newTagInputEl;
  const infoDrawer = infoOpen
    ? el(
        'aside',
        { className: 'panel-box', 'aria-label': '风格标签与技术规范' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '标签、档案导出与规范原文'),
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
              ? (state.confirmDeletePackId === pKey
                  ? el(
                      'div',
                      { className: 'btn-row' },
                      el('button', { type: 'button', className: 'btn btn-danger btn-compact', onClick: () => actions.deletePersonalPack(pack.id) }, '确认删除'),
                      el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.setConfirmDeletePack('') }, '取消'),
                    )
                  : el('button', { type: 'button', className: 'btn btn-danger btn-compact', onClick: () => actions.setConfirmDeletePack(pKey) }, '删除'))
              : null,
          ),
        ),
        boardRef
          ? el(
              'div',
              { className: 'trait-section' },
              el('strong', {}, `关联画板模板（${boardRef.tool_name || boardRef.tool_id}）`),
              el('p', { className: 'mono-sm' }, boardRef.location),
              el(
                'div',
                { className: 'btn-row' },
                /^https:\/\//i.test(boardRef.location) && isSafeHttpsUrl(boardRef.location)
                  ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.openExternalUrl(boardRef.location) }, '打开画板')
                  : null,
                el('button', { type: 'button', className: 'btn btn-primary btn-compact', onClick: triggerBoardSync }, '从画板重新同步'),
              ),
            )
          : null,
        el(
          'div',
          { className: 'trait-section' },
          el('strong', {}, '自定义标签'),
          el(
            'div',
            { className: 'btn-row' },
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

  // Left Stage: Isolated Preview Box + Elements
  const imgs = pack.preview_images || [];
  let stageContent;
  if (imgs.length > 0) {
    const imgIdx = Math.max(0, Math.min(imgs.length - 1, state.slideIndex || 0));
    stageContent = el(
      'div',
      { className: `detail-canvas-frame ${narrowPreview ? 'narrow' : ''}` },
      el('img', { className: 'awwwards-hero-img', src: imgs[imgIdx], alt: `${zh.subtitle} 截图 ${imgIdx + 1}` }),
      imgs.length > 1
        ? el(
            'div',
            { className: 'hero-img-controls' },
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(-1, imgs.length) }, '‹ 上一张'),
            el('span', { className: 'badge metric-num' }, `${imgIdx + 1} / ${imgs.length}`),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.stepSlide(1, imgs.length) }, '下一张 ›'),
          )
        : null,
    );
  } else if (parsed.mode === 'multi' && parsed.slides.showcase && !narrowPreview) {
    stageContent = el(
      'div',
      { className: 'detail-canvas-frame' },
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
  } else if (parsed.mode === 'multi' && parsed.slides.mobile && narrowPreview) {
    stageContent = el(
      'div',
      { className: 'detail-canvas-frame narrow' },
      el(
        'div',
        { className: 'scaled-stage scaled-stage-mobile', 'data-base-w': '410' },
        el('iframe', {
          className: 'scaled-stage-iframe-mobile',
          sandbox: '',
          title: `${zh.subtitle} 窄屏样张`,
          srcdoc: wrapSandboxSlide(parsed.slides.mobile, tokens, parsed.headCss, mode),
        }),
      ),
    );
  } else if (parsed.mode === 'legacy' && parsed.fullHtml) {
    stageContent = el(
      'div',
      { className: `detail-canvas-frame ${narrowPreview ? 'narrow' : ''}` },
      el(
        'div',
        { className: 'scaled-stage scaled-stage-hero', 'data-base-w': narrowPreview ? '410' : '1024' },
        el('iframe', {
          className: 'scaled-stage-iframe',
          sandbox: '',
          title: `${zh.subtitle} 整页样张`,
          srcdoc: applyLegacyThemeMode(parsed.fullHtml, mode),
        }),
      ),
    );
  } else {
    stageContent = el(
      'div',
      { className: `detail-canvas-frame ${narrowPreview ? 'narrow' : ''}` },
      renderSpecimenThumb(pack, zh, { theme: mode, schematic: false }),
    );
  }

  const elementsSection = (parsed.mode === 'multi' && (parsed.slides.workbench || parsed.slides.mobile))
    ? el(
        'section',
        { className: 'spec-block' },
        el('div', { className: 'ledger-head' }, el('span', { className: 'ledger-kicker' }, 'ELEMENTS'), el('strong', {}, '组件与移动端切面实景')),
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
                  { className: 'element-frame' },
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

  const leftStageCol = el(
    'div',
    { className: 'stage-col' },
    el(
      'div',
      { className: 'detail-stage-box' },
      el(
        'div',
        { className: 'detail-stage-controls' },
        el('span', { className: 'help-note' }, '独立样张预览台（与工作台亮暗隔离）'),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'div',
            { className: 'segmented-group', role: 'group', 'aria-label': '样张视口宽度' },
            el(
              'button',
              {
                type: 'button',
                className: `seg-btn ${!narrowPreview ? 'active' : ''}`,
                onClick: () => {
                  if (narrowPreview) actions.toggleDrawer('tokensDrawer');
                },
              },
              '桌面 1024px',
            ),
            el(
              'button',
              {
                type: 'button',
                className: `seg-btn ${narrowPreview ? 'active' : ''}`,
                onClick: () => {
                  if (!narrowPreview) actions.toggleDrawer('tokensDrawer');
                },
              },
              '窄屏 390px',
            ),
          ),
          el(
            'div',
            { className: 'segmented-group', role: 'group', 'aria-label': '样张亮暗模式' },
            el(
              'button',
              {
                type: 'button',
                className: `seg-btn ${mode !== 'dark' ? 'active' : ''}`,
                onClick: () => actions.setSpecimenTheme('light'),
              },
              '样张浅色',
            ),
            el(
              'button',
              {
                type: 'button',
                className: `seg-btn ${mode === 'dark' ? 'active' : ''}`,
                onClick: () => actions.setSpecimenTheme('dark'),
              },
              '样张深色',
            ),
          ),
        ),
      ),
      el('div', { className: 'detail-stage-body' }, stageContent),
    ),
    elementsSection,
  );

  // Right Spec Col
  const paletteBlocks = [
    { role: '60% 主底色', bg: bgFill, fg: textHex, hex: bgHex },
    { role: '30% 层次面', bg: mutedHex, fg: textHex, hex: pickToken(tokens, ['--ui-surface-muted', '--surface-rail', '--bg-canvas-mid'], mutedHex) },
    { role: '卡片与正文', bg: surfaceHex, fg: textHex, hex: pickToken(tokens, ['--ui-surface', '--surface-glass', '--surface-solid-drawer'], surfaceHex) },
    { role: '10% 主强调', bg: accentHex, fg: accentInkHex, hex: pickToken(tokens, ['--ui-accent', '--accent-coral', '--accent-primary'], accentHex) },
  ].filter((item) => isSafeColor(item.hex || item.bg) || isSafeGradient(item.bg));

  const swatchStr = paletteBlocks.map((b) => `${b.role}:${b.hex || b.bg}`).join(', ');
  const catTags = (pack.tags?.category || []).map((c) => CATEGORY_LABELS[c] || c);
  const allPills = [...catTags, ...customTags];

  const rightSpecCol = el(
    'aside',
    { className: 'detail-spec-col' },
    el(
      'section',
      { className: 'spec-block' },
      el('div', { className: 'ledger-kicker' }, '风格说明与语气'),
      el('p', { style: { margin: 0, fontWeight: 600 } }, zh.summary),
      zh.rationale ? el('p', { className: 'help-note' }, `色彩依据：${zh.rationale}`) : null,
      zh.copyVoice ? el('p', { className: 'help-note' }, `文案语气：${zh.copyVoice}`) : null,
      zh.tensionHint ? el('p', { className: 'help-note' }, `张力提示：${zh.tensionHint}`) : null,
      allPills.length ? el('div', { className: 'btn-row' }, ...allPills.map((t) => el('span', { className: 'badge' }, t))) : null,
    ),
    el(
      'section',
      { className: 'spec-block' },
      el(
        'div',
        { className: 'ledger-head' },
        el('span', { className: 'ledger-kicker' }, '主题色阶与比例（点击复制）'),
        el('span', { className: 'mono-sm' }, mode.toUpperCase()),
      ),
      el(
        'div',
        { className: 'swatch-grid' },
        ...paletteBlocks.map((b) => {
          const hexUpper = String(b.hex || b.bg).toUpperCase();
          return el(
            'button',
            {
              type: 'button',
              className: 'swatch-tile',
              style: { background: b.bg, color: b.fg, borderColor: borderHex },
              onClick: async () => {
                let copied = false;
                try {
                  if (navigator?.clipboard?.writeText) {
                    await navigator.clipboard.writeText(hexUpper);
                    copied = true;
                  }
                } catch {
                  copied = false;
                }
                if (copied) {
                  actions.showToast(`已复制色值 ${hexUpper}`);
                } else {
                  deliverAction(hexUpper, `${b.role} 色值`, actions, { reason: `复制色值 ${hexUpper}` });
                }
              },
            },
            el(
              'div',
              { className: 'swatch-tile-top' },
              el('span', { className: 'swatch-tile-aa' }, 'Aa'),
              el('span', { className: 'swatch-copy-cue' }, '复制'),
            ),
            el(
              'div',
              { className: 'swatch-tile-meta' },
              el('span', {}, b.role),
              el('strong', {}, hexUpper),
            ),
          );
        }),
      ),
    ),
    el(
      'section',
      { className: 'spec-block' },
      el('div', { className: 'ledger-kicker' }, '反套路禁用清单（Anti-Slop）'),
      zh.antiSlop.length
        ? el('ul', { className: 'plain-rules' }, ...zh.antiSlop.map((r) => el('li', {}, r)))
        : el('p', { className: 'help-note' }, '无额外限制'),
      zh.notFor.length
        ? [
            el('div', { className: 'ledger-kicker', style: { marginTop: '6px' } }, '慎用场景'),
            el('ul', { className: 'plain-rules' }, ...zh.notFor.map((r) => el('li', {}, r))),
          ]
        : null,
      el(
        'div',
        { className: 'btn-row', style: { marginTop: '6px' } },
        el(
          'button',
          {
            type: 'button',
            className: 'btn btn-outline btn-compact',
            onClick: () => deliverAction(`请参考「${zh.subtitle}」配色与字体方案（${swatchStr}）设计当前界面。`, `${zh.subtitle} 配色参考`, actions),
          },
          '发送配色与规范给助手',
        ),
      ),
    ),
  );

  return el(
    'section',
    { className: 'stack-view' },
    topBar,
    infoDrawer,
    el('div', { className: 'detail-layout' }, leftStageCol, rightSpecCol),
  );
}

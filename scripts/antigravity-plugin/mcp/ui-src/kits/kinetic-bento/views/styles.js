import { CATEGORY_LABELS } from '../../../core/store.js';
import { sanitizeDraftCount, uniqueSlug } from '../../../core/validators.js';
import { localizeDesignTool, localizePack, localizeTag } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';
import { packKeyOf, packSwatches, renderSpecimenThumb } from '../specimen-thumb.js';

const QUICK_CATEGORIES = [
  ['all', '全部'],
  ['landing', 'Landing Page'],
  ['workbench', '工作台'],
  ['ledger', '工具 / 账本'],
  ['reading', '阅读'],
];

function searchSvg() {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'search-icon');
  svg.setAttribute('viewBox', '0 0 16 16');
  svg.setAttribute('width', '15');
  svg.setAttribute('height', '15');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '1.6');
  svg.setAttribute('aria-hidden', 'true');
  const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  c.setAttribute('cx', '7');
  c.setAttribute('cy', '7');
  c.setAttribute('r', '4.5');
  const l = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  l.setAttribute('d', 'M10.5 10.5L14 14');
  svg.append(c, l);
  return svg;
}

export function renderStylesView(state, actions) {
  const {
    filteredPacks = [],
    allDynamicTags = [],
    categoryFilter,
    sourceFilter,
    modeFilter,
    tagFilter,
    searchQuery,
    draftPackIds = [],
    draftLibraryIds = [],
    draftCount,
    diminishingReturnsNote,
    uiDrafts,
    openDrawers = {},
  } = state;

  const allPacks = state.data.packs || [];
  const cmdPrefix = state.data.shortcut_prefix || 'maus';
  const designTools = state.data.design_tools || [];
  const designLibraries = state.data.design_libraries?.libraries || [];
  const connectedDesignTools = designTools.filter((t) => (t.detected_via || []).length > 0);
  const taste = state.data.taste_profile || {};
  const tasteDraft = uiDrafts?.taste || {
    default_mode: taste.default_mode || 'standard',
    whitespace_pref: taste.whitespace_pref || 'balanced',
    extraction_mode: taste.extraction_mode === 'maus_light' ? 'maus_light' : 'board_first',
    copy_voice: taste.copy_voice || '',
    newLike: '',
    newDislike: '',
  };
  const extractionMode = taste.extraction_mode === 'maus_light' ? 'maus_light' : 'board_first';
  const BOARD_TOOL_IDS = new Set(['figma-mcp', 'penpot-mcp', 'pencil-mcp', 'stitch-mcp']);
  const connectedBoardTools = connectedDesignTools.filter(
    (t) => BOARD_TOOL_IDS.has(t.id)
      || (t.capabilities || []).some((c) => c === 'write-canvas' || c === 'read-write-canvas' || c === 'ai-screen-gen'),
  );
  const modeCue = extractionMode === 'maus_light'
    ? '【轻量 MAUS 版：跳过画板，直接提取风格 4 件套】'
    : (connectedBoardTools.length
        ? `（已连画板：${connectedBoardTools.map((t) => localizeDesignTool(t).name).join(' / ')}；优先在画板建私有模板再回流 MAUS，或改选轻量 MAUS 版）`
        : '（如未接画板工具，可用轻量 MAUS 默认方法提取 4 件套）');

  const activeAdvancedCount = (sourceFilter !== 'all' ? 1 : 0) + (modeFilter !== 'all' ? 1 : 0) + (tagFilter ? 1 : 0);

  let urlInputEl;
  const addStyleDrawer = openDrawers.addStyleDrawer
    ? el(
        'div',
        { className: 'panel-box', 'data-scroll-target': 'add-style-drawer' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '添加或提取新风格'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('addStyleDrawer') }, '收起'),
        ),
        el(
          'div',
          { className: 'trait-section' },
          el(
            'div',
            { className: 'chip-group', role: 'group', 'aria-label': '模板制作方式' },
            ...[
              ['board_first', '画板私有模板优先（推荐）'],
              ['maus_light', '轻量 MAUS 版（省消耗）'],
            ].map(([mKey, mLabel]) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${extractionMode === mKey ? 'active' : ''}`,
                  onClick: () => actions.saveTasteProfile({
                    default_mode: taste.default_mode || 'standard',
                    whitespace_pref: taste.whitespace_pref || 'balanced',
                    studio_skin: taste.studio_skin || 'mineral',
                    copy_voice: taste.copy_voice || '',
                    extraction_mode: mKey,
                  }),
                },
                mLabel,
              ),
            ),
          ),
          el(
            'p',
            { className: 'help-note' },
            extractionMode === 'maus_light'
              ? '已选轻量模式：跳过画板创建，直接提取 4 件套入库 MAUS。'
              : (connectedBoardTools.length
                  ? `已连画板：${connectedBoardTools.map((t) => localizeDesignTool(t).name).join(' / ')}，将优先在画板构建私有模板再回流。`
                  : '当前未连画板工具，将自动走轻量 MAUS 版。'),
          ),
        ),
        el(
          'div',
          { className: 'inline-add-row' },
          (urlInputEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'new-style-url',
            placeholder: '输入参考网站链接，例如 https://linear.app',
            value: uiDrafts?.newStyleUrl || '',
            onInput: (e) => actions.setUiDraft('newStyleUrl', e.target.value),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-primary',
              onClick: () => {
                const rawUrl = urlInputEl.value.trim();
                const prompt = rawUrl
                  ? `/${cmdPrefix}-new-style 请拆解网站「${rawUrl}」的版式骨架、配色比例与字体节奏，生成预览后按默认规则或我确认的名称存成个人风格卡。${modeCue}`
                  : `/${cmdPrefix}-new-style 请问我想参考哪个网站，并帮我拆解存成个人风格卡。${modeCue}`;
                deliverAction(prompt, '从网站拆解新风格指令', actions, {
                  mode: 'quick',
                  title: 'MAUS · 收录新风格卡',
                  tags: ['maus-style'],
                });
              },
            },
            '拆解并学习',
          ),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              onClick: () =>
                deliverAction(
                  `/${cmdPrefix}-new-style 我准备发送参考截图或设计稿，请引导我发送后拆解成可复用的个人风格卡。${modeCue}`,
                  '发截图/设计稿建新风格指令',
                  actions,
                  { mode: 'quick', title: 'MAUS · 截图建风格卡', tags: ['maus-style'] },
                ),
            },
            '发截图 / 设计稿拆解',
          ),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline btn-compact',
              onClick: () =>
                deliverAction(
                  `/${cmdPrefix}-new-style 请分析我当前项目的配色、字体与布局，提取成一套可复用的个人风格卡。${modeCue}`,
                  '从当前项目提取风格卡指令',
                  actions,
                  { mode: 'current' },
                ),
            },
            '从当前项目提取',
          ),
        ),
      )
    : null;

  const advancedFilterDrawer = openDrawers.advancedFilterDrawer
    ? el(
        'div',
        { className: 'panel-box' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '更多筛选与标签'),
          el(
            'div',
            { className: 'btn-row' },
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.resetFilters() }, '重置筛选'),
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('advancedFilterDrawer') }, '收起'),
          ),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'div',
            { className: 'chip-group', role: 'group', 'aria-label': '按来源筛选' },
            ...[['all', '全部来源'], ['builtin', '内置预设'], ['personal', '个人收藏']].map(([key, label]) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${sourceFilter === key ? 'active' : ''}`,
                  onClick: () => actions.setSourceFilter(key),
                },
                label,
              ),
            ),
          ),
          el(
            'div',
            { className: 'chip-group', role: 'group', 'aria-label': '按视觉取向筛选' },
            ...[['all', '全部取向'], ['standard', '稳健克制'], ['creative', '视觉张力']].map(([key, label]) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${modeFilter === key ? 'active' : ''}`,
                  onClick: () => actions.setModeFilter(key),
                },
                label,
              ),
            ),
          ),
        ),
        el(
          'div',
          { className: 'trait-section' },
          el('span', { className: 'help-note' }, '全部标签：'),
          el(
            'div',
            { className: 'chip-group' },
            ...allDynamicTags.map((item) =>
              el(
                'button',
                {
                  type: 'button',
                  className: `filter-chip ${tagFilter === item.tag ? 'active' : ''}`,
                  onClick: () => actions.setTagFilter(item.tag),
                },
                `${localizeTag(item.tag)} (${item.count})`,
              ),
            ),
          ),
        ),
      )
    : null;

  let modeSelectEl;
  let wsSelectEl;
  let newLikeEl;
  let newDislikeEl;

  function renderTraitChips(list, field) {
    return el(
      'div',
      { className: 'btn-row' },
      ...list.map((trait) =>
        el(
          'span',
          { className: 'chip chip-editable' },
          el('span', {}, trait),
          el(
            'button',
            {
              type: 'button',
              className: 'chip-del',
              'aria-label': `删除 ${trait}`,
              onClick: () => {
                const next = list.filter((x) => x !== trait);
                actions.saveTasteProfile({ [field]: next }, { clearTraitField: '_' });
              },
            },
            '×',
          ),
        ),
      ),
    );
  }

  const visualTasteDrawer = openDrawers.visualTasteDrawer
    ? el(
        'div',
        { className: 'panel-box' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '我的视觉偏好'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('visualTasteDrawer') }, '收起'),
        ),
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '默认视觉取向'),
            (modeSelectEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'taste-mode',
                value: tasteDraft.default_mode,
                onChange: (e) => actions.setUiDraft('taste', { default_mode: e.target.value }),
              },
              el('option', { value: 'standard', selected: tasteDraft.default_mode === 'standard' }, '稳健克制'),
              el('option', { value: 'creative', selected: tasteDraft.default_mode === 'creative' }, '视觉张力'),
            )),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '页面松紧密度'),
            (wsSelectEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'taste-ws',
                value: tasteDraft.whitespace_pref,
                onChange: (e) => actions.setUiDraft('taste', { whitespace_pref: e.target.value }),
              },
              el('option', { value: 'dense', selected: tasteDraft.whitespace_pref === 'dense' }, '紧凑高效'),
              el('option', { value: 'balanced', selected: tasteDraft.whitespace_pref === 'balanced' }, '均衡留白'),
              el('option', { value: 'airy', selected: tasteDraft.whitespace_pref === 'airy' }, '宽松呼吸感'),
            )),
          ),
        ),
        el('div', { className: 'trait-section' }, el('strong', {}, '喜欢的设计特征'), renderTraitChips(taste.liked_traits || [], 'liked_traits')),
        el(
          'div',
          { className: 'inline-add-row' },
          (newLikeEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'taste-like',
            value: tasteDraft.newLike || '',
            placeholder: '写一条喜欢的设计特征…',
            onInput: (e) => actions.setUiDraft('taste', { newLike: e.target.value }),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => {
                const v = newLikeEl.value.trim();
                if (!v) {
                  actions.reportValidationError('请先填写一条喜欢的设计特征再添加。');
                  return;
                }
                const merged = Array.from(new Set([...(taste.liked_traits || []), v]));
                actions.saveTasteProfile({ liked_traits: merged }, { clearTraitField: 'newLike' });
              },
            },
            '+ 添加',
          ),
        ),
        el('div', { className: 'trait-section' }, el('strong', {}, '避开的反例'), renderTraitChips(taste.disliked_traits || [], 'disliked_traits')),
        el(
          'div',
          { className: 'inline-add-row' },
          (newDislikeEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'taste-dislike',
            value: tasteDraft.newDislike || '',
            placeholder: '写一条要避开的界面套路…',
            onInput: (e) => actions.setUiDraft('taste', { newDislike: e.target.value }),
          })),
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-outline',
              onClick: () => {
                const v = newDislikeEl.value.trim();
                if (!v) {
                  actions.reportValidationError('请先填写一条避开的特征再添加。');
                  return;
                }
                const merged = Array.from(new Set([...(taste.disliked_traits || []), v]));
                actions.saveTasteProfile({ disliked_traits: merged }, { clearTraitField: 'newDislike' });
              },
            },
            '+ 添加',
          ),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-ink',
              onClick: () =>
                actions.saveTasteProfile({
                  default_mode: modeSelectEl.value,
                  whitespace_pref: wsSelectEl.value,
                }),
            },
            '保存视觉偏好',
          ),
        ),
      )
    : null;

  // Selected items & summary for Draft Generator + Conditional Compare Dock
  const chosenPackItems = draftPackIds.map((k) => {
    const hasSrc = k.includes(':');
    const src = hasSrc ? k.split(':', 2)[0] : 'builtin';
    const cleanId = hasSrc ? k.split(':', 2)[1] : k;
    const found = allPacks.find((p) => (p.source || 'builtin') === src && p.id === cleanId)
      || allPacks.find((p) => p.id === cleanId);
    const shortName = found ? localizePack(found).subtitle : cleanId;
    return {
      key: k,
      pack: found,
      shortLabel: (src === 'personal' && !shortName.includes('个人')) ? `${shortName}(个人)` : shortName,
      label: found ? `${shortName}(${found.id})` : cleanId,
      remove: () => actions.toggleDraftPack(k),
    };
  });
  const chosenLibItems = draftLibraryIds
    .map((lid) => designLibraries.find((l) => l.id === lid))
    .filter(Boolean)
    .map((lib) => ({
      key: `lib:${lib.id}`,
      label: `${lib.tool_name || lib.tool_id}：${lib.name}（${lib.location}）`,
      shortLabel: lib.name,
      remove: () => actions.toggleDraftLibrary(lib.id),
    }));

  const totalSelected = chosenPackItems.length + chosenLibItems.length;
  const chosenSummary = totalSelected
    ? [...chosenPackItems.map((x) => x.label), ...chosenLibItems.map((x) => x.label)].join('、')
    : '当前风格';

  let draftCountEl;
  const triggerGenerateDrafts = () => {
    const rawVal = draftCountEl?.value;
    const finalCount = rawVal !== undefined ? sanitizeDraftCount(rawVal) : draftCount;
    if (finalCount !== draftCount) actions.setDraftCount(finalCount);
    const finalPrompt = `/${cmdPrefix} 请参考 [${chosenSummary}]，为当前项目生成 ${finalCount} 套布局不同的界面初稿，并汇总到可批注的对比画板里供我挑选。`;
    deliverAction(finalPrompt, `生成 ${finalCount} 套对比初稿指令`, actions, { mode: 'current' });
  };

  // Top Header & Bordered Toolbar (Decoupled Draft Generator lives here cleanly!)
  const pageHeader = el(
    'div',
    { className: 'page-header-strip' },
    el(
      'div',
      {},
      el('h2', { className: 'page-title' }, '前端风格样张库'),
      el('p', { className: 'page-desc' }, '点击任意样张查看双模式规格、慎用场景与反套路规则；点「☐ 对比」选满 2 套即可并排对照。'),
    ),
    el(
      'div',
      { className: 'btn-row' },
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.addStyleDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
          onClick: () => actions.toggleDrawer('addStyleDrawer'),
        },
        '+ 添加 / 提取新风格',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.visualTasteDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
          onClick: () => actions.toggleDrawer('visualTasteDrawer'),
        },
        '我的视觉偏好',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.advancedFilterDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
          onClick: () => actions.toggleDrawer('advancedFilterDrawer'),
        },
        activeAdvancedCount ? `更多筛选 (${activeAdvancedCount})` : '更多筛选',
      ),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.bundleDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
          onClick: () => actions.toggleDrawer('bundleDrawer'),
        },
        '导入 / 导出',
      ),
    ),
  );

  const toolbar = el(
    'div',
    { className: 'styles-toolbar' },
    el(
      'div',
      { className: 'toolbar-top' },
      el(
        'div',
        { className: 'search-wrap' },
        searchSvg(),
        el('input', {
          type: 'search',
          className: 'search-input',
          'data-focus-key': 'styles-search',
          placeholder: '搜索风格名称、使用场景或关键词…',
          value: searchQuery,
          'aria-label': '搜索前端风格',
          onInput: (e) => actions.setSearchQuery(e.target.value),
        }),
      ),
      el(
        'div',
        { className: 'toolbar-draft-group', role: 'group', 'aria-label': '按数量生成对比初稿' },
        (draftCountEl = el('select', {
          className: 'select-compact',
          'data-focus-key': 'draft-count',
          value: String(draftCount),
          'aria-label': '生成对比初稿数量',
          onChange: (e) => actions.setDraftCount(e.target.value),
        },
        ...[3, 5, 8].map((n) => el('option', { value: String(n), selected: Number(draftCount) === n }, `${n} 套方案`)),
        (![3, 5, 8].includes(Number(draftCount)))
          ? el('option', { value: String(draftCount), selected: true }, `${draftCount} 套方案`)
          : null)),
        el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: triggerGenerateDrafts }, '生成对比初稿'),
      ),
    ),
    el(
      'div',
      { className: 'chip-group', 'data-styles-pills': '1', role: 'group', 'aria-label': '常用场景筛选' },
      ...QUICK_CATEGORIES.map(([key, label]) =>
        el(
          'button',
          {
            type: 'button',
            className: `filter-chip ${categoryFilter === key && !tagFilter ? 'active' : ''}`,
            onClick: () => {
              if (tagFilter) actions.setTagFilter('');
              actions.setCategoryFilter(key);
            },
          },
          label,
        ),
      ),
      tagFilter
        ? el(
            'button',
            { type: 'button', className: 'filter-chip active', onClick: () => actions.setTagFilter('') },
            `${localizeTag(tagFilter)} ×`,
          )
        : null,
      (categoryFilter !== 'all' || sourceFilter !== 'all' || modeFilter !== 'all' || tagFilter || searchQuery)
        ? el('button', { type: 'button', className: 'btn btn-ghost btn-compact', onClick: () => actions.resetFilters() }, '重置筛选')
        : null,
    ),
    diminishingReturnsNote ? el('p', { className: 'warn-inline' }, diminishingReturnsNote) : null,
  );

  // Side-by-Side 2-Pack Comparison Drawer
  const comparePacks = chosenPackItems.map((x) => x.pack).filter(Boolean).slice(0, 2);
  const comparePanel = (openDrawers.compareDrawer && comparePacks.length >= 2)
    ? el(
        'section',
        { className: 'panel-box', 'data-scroll-target': 'compare-panel' },
        el(
          'div',
          { className: 'card-head-row' },
          el('h3', { className: 'section-heading' }, '双栏风格并排对比'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('compareDrawer') }, '收起对比'),
        ),
        el(
          'div',
          { className: 'compare-grid' },
          ...comparePacks.map((pk, idx) => {
            const pzh = localizePack(pk);
            const pKey = packKeyOf(pk);
            const tok = pk.tokens?.light || {};
            const acc = safeSwatch(tok['--ui-accent'] || tok['--accent-coral'] || tok['--accent-primary'], '#1d4ed8');
            return el(
              'article',
              { className: 'compare-col' },
              el(
                'div',
                { className: 'card-head-row' },
                el('div', {}, el('span', { className: 'ledger-kicker' }, `方案 ${idx === 0 ? 'A' : 'B'}`), el('h4', { className: 'drawer-title', style: { margin: '2px 0 0' } }, pzh.subtitle)),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-primary btn-compact',
                    onClick: () => deliverAction(`/${cmdPrefix} 请为当前项目拍板采用「${pzh.subtitle}」（${pk.id}）作为前端视觉风格契约。`, `采用 ${pzh.subtitle}`, actions, { mode: 'current' }),
                  },
                  '拍板采用此风格',
                ),
              ),
              el(
                'button',
                { type: 'button', className: 'specimen-click-surface', onClick: () => actions.navigate('styleDetail', pKey) },
                el('div', { className: 'specimen-frame-wrap' }, renderSpecimenThumb(pk, pzh, { theme: state.previewTheme, schematic: false })),
              ),
              el('div', { className: 'compare-metric-row' }, el('span', { className: 'muted' }, '主强调色'), el('strong', { className: 'mono-sm' }, acc.toUpperCase())),
              el('div', { className: 'compare-metric-row' }, el('span', { className: 'muted' }, '文案语气'), el('span', {}, pzh.copyVoice)),
              pzh.antiSlop.length
                ? el('ul', { className: 'plain-rules' }, ...pzh.antiSlop.slice(0, 3).map((r) => el('li', {}, r)))
                : null,
            );
          }),
        ),
      )
    : null;

  // Curated Specimen Grid
  const styleCards = filteredPacks.map((pack, i) => {
    const pKey = packKeyOf(pack);
    const isChecked = draftPackIds.includes(pKey) || (pack.source === 'builtin' && draftPackIds.includes(pack.id));
    const zh = localizePack(pack);
    const swatches = packSwatches(pack, state.previewTheme);
    const firstTag = (pack.tags?.custom?.[0]) || localizeTag(pack.tags?.category?.[0] || '');

    return el(
      'article',
      { className: `specimen-item ${isChecked ? 'is-active' : ''}` },
      el(
        'div',
        { className: 'specimen-frame-wrap' },
        el(
          'button',
          {
            type: 'button',
            className: 'specimen-click-surface',
            'aria-label': `打开「${zh.subtitle}」风格规格`,
            onClick: () => actions.navigate('styleDetail', pKey),
          },
          renderSpecimenThumb(pack, zh, { theme: state.previewTheme, schematic: true }),
        ),
      ),
      el(
        'div',
        { className: 'specimen-foot' },
        el(
          'div',
          { className: 'specimen-meta' },
          el(
            'div',
            { className: 'specimen-title-row' },
            el('span', { className: 'specimen-idx metric-num' }, String(i + 1).padStart(2, '0')),
            el('span', { className: 'specimen-name' }, zh.subtitle),
            el('span', { className: 'specimen-source-tag' }, pack.source === 'personal' ? '个人收藏' : '内置预设'),
            firstTag ? el('span', { className: 'badge' }, firstTag) : null,
          ),
          el('p', { className: 'specimen-desc' }, zh.summary),
        ),
        el(
          'div',
          { className: 'specimen-right-meta' },
          el(
            'div',
            { className: 'specimen-foot-actions' },
            el(
              'div',
              { className: 'swatch-trio', 'aria-hidden': 'true' },
              ...swatches.map((hex) => el('span', { className: 'swatch-sq', style: { backgroundColor: safeSwatch(hex) } })),
            ),
            el(
              'button',
              {
                type: 'button',
                className: `specimen-compare-btn ${isChecked ? 'checked' : ''}`,
                'aria-pressed': isChecked ? 'true' : 'false',
                onClick: () => actions.toggleDraftPack(pKey),
              },
              el('span', { className: 'cmp-box', 'aria-hidden': 'true' }, isChecked ? '✓' : ''),
              el('span', {}, isChecked ? '已选' : '对比'),
            ),
            el(
              'button',
              {
                type: 'button',
                className: 'specimen-inspect-cue',
                onClick: () => actions.navigate('styleDetail', pKey),
              },
              '查看规格 ↗',
            ),
          ),
        ),
      ),
    );
  });

  // External Design Libraries (Mineral Hairline Ledger)
  const libDraft = uiDrafts?.libraryForm || { toolId: '', name: '', location: '', tags: '', note: '' };
  const toolOptions = connectedDesignTools.length
    ? connectedDesignTools.map((t) => ({ id: t.id, name: localizeDesignTool(t).name }))
    : [
        { id: 'figma-mcp', name: 'Figma 官方连接器' },
        { id: 'stitch-mcp', name: 'Google Stitch' },
      ];
  const defaultToolId = libDraft.toolId || toolOptions[0]?.id || 'custom';
  let libToolEl;
  let libNameEl;
  let libLocEl;
  let libTagsEl;
  let libNoteEl;

  const linkLibraryForm = openDrawers.linkLibraryDrawer
    ? el(
        'div',
        { className: 'panel-box' },
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '设计工具'),
            (libToolEl = el(
              'select',
              {
                className: 'input-field',
                'data-focus-key': 'lib-tool',
                value: defaultToolId,
                onChange: (e) => actions.setUiDraft('libraryForm', { toolId: e.target.value }),
              },
              ...toolOptions.map((o) => el('option', { value: o.id, selected: defaultToolId === o.id }, o.name)),
              el('option', { value: 'custom', selected: defaultToolId === 'custom' }, '其他设计工具'),
            )),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '设计库名称'),
            (libNameEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'lib-name',
              value: libDraft.name || '',
              placeholder: '例如：Figma 品牌组件库',
              onInput: (e) => actions.setUiDraft('libraryForm', { name: e.target.value }),
            })),
          ),
        ),
        el(
          'label',
          { className: 'field-label' },
          el('span', {}, '设计文件链接或项目 ID'),
          (libLocEl = el('input', {
            type: 'text',
            className: 'input-field',
            'data-focus-key': 'lib-loc',
            value: libDraft.location || '',
            placeholder: 'https://www.figma.com/design/... 或 Stitch 项目名',
            onInput: (e) => actions.setUiDraft('libraryForm', { location: e.target.value }),
          })),
        ),
        el(
          'div',
          { className: 'form-grid-2' },
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '标签'),
            (libTagsEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'lib-tags',
              value: libDraft.tags || '',
              placeholder: 'Landing Page, 电商官网',
              onInput: (e) => actions.setUiDraft('libraryForm', { tags: e.target.value }),
            })),
          ),
          el(
            'label',
            { className: 'field-label' },
            el('span', {}, '备注'),
            (libNoteEl = el('input', {
              type: 'text',
              className: 'input-field',
              'data-focus-key': 'lib-note',
              value: libDraft.note || '',
              placeholder: '可选，逗号分隔标签',
              onInput: (e) => actions.setUiDraft('libraryForm', { note: e.target.value }),
            })),
          ),
        ),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-primary',
              onClick: () => {
                const lName = libNameEl.value.trim();
                const lLoc = libLocEl.value.trim();
                if (!lName || !lLoc) {
                  actions.reportValidationError('请先填写「设计库名称」和「设计文件链接或项目 ID」。');
                  return;
                }
                const pickedToolId = libToolEl.value || 'custom';
                const matchedOpt = toolOptions.find((o) => o.id === pickedToolId);
                const baseId = uniqueSlug(lName, 'ext-lib', designLibraries.map((x) => x.id));
                const tagsArr = libTagsEl.value.split(/[,，]/).map((s) => s.trim()).filter(Boolean);
                actions.saveDesignLibraries(
                  [
                    ...designLibraries,
                    {
                      id: baseId,
                      name: lName,
                      tool_id: pickedToolId,
                      tool_name: matchedOpt?.name || '外部设计工具',
                      location: lLoc,
                      tags: tagsArr,
                      note: libNoteEl.value.trim(),
                    },
                  ],
                  { resetForm: true },
                );
              },
            },
            '保存',
          ),
          el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.toggleDrawer('linkLibraryDrawer') }, '取消'),
        ),
      )
    : null;

  const tfLower = tagFilter.trim().toLowerCase();
  const qLower = searchQuery.trim().toLowerCase();
  const filteredLibraries = designLibraries.filter((lib) => {
    if (tfLower) {
      const lTags = (lib.tags || []).map((t) => String(t).toLowerCase());
      if (!lTags.some((t) => t === tfLower || t.includes(tfLower))) return false;
    }
    if (qLower) {
      const hay = [lib.name, lib.tool_name, lib.location, lib.note, ...(lib.tags || [])].join(' ').toLowerCase();
      if (!hay.includes(qLower)) return false;
    }
    return true;
  });

  const librariesSection = el(
    'section',
    { className: 'tools-section', style: { marginTop: '28px' } },
    el(
      'div',
      { className: 'block-head' },
      el('h3', { className: 'section-heading' }, '外部设计库'),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.linkLibraryDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
          onClick: () => actions.toggleDrawer('linkLibraryDrawer'),
        },
        openDrawers.linkLibraryDrawer ? '收起' : '+ 接入我的外部库',
      ),
    ),
    linkLibraryForm,
    filteredLibraries.length
      ? el(
          'div',
          { className: 'tools-ledger-catalog' },
          ...filteredLibraries.map((lib) => {
            const libChecked = draftLibraryIds.includes(lib.id);
            const directPrompt = `/${cmdPrefix} 请通过「${lib.tool_name || lib.tool_id}」读取我的设计库「${lib.name}」（位置：${lib.location}${lib.note ? `，备注：${lib.note}` : ''}），按其规范制作界面。`;
            return el(
              'div',
              { className: 'tool-ledger-row' },
              el(
                'div',
                {},
                el('div', { className: 'tool-item-head' }, el('strong', { className: 'tool-name' }, lib.name), el('span', { className: 'badge' }, lib.tool_name || lib.tool_id)),
                el('p', { className: 'mono-sm', style: { marginTop: '4px' } }, lib.location),
                lib.note ? el('p', { className: 'help-note', style: { marginTop: '4px' } }, lib.note) : null,
              ),
              el(
                'div',
                { className: 'btn-row' },
                el(
                  'button',
                  {
                    type: 'button',
                    className: `specimen-compare-btn ${libChecked ? 'checked' : ''}`,
                    'aria-pressed': libChecked ? 'true' : 'false',
                    onClick: () => actions.toggleDraftLibrary(lib.id),
                  },
                  el('span', { className: 'cmp-box', 'aria-hidden': 'true' }, libChecked ? '✓' : ''),
                  el('span', {}, libChecked ? '已选' : '对比'),
                ),
                el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => deliverAction(directPrompt, `读取外部库「${lib.name}」指令`, actions) }, '按此库出稿'),
                el('button', { type: 'button', className: 'btn btn-danger btn-compact', onClick: () => actions.saveDesignLibraries(designLibraries.filter((x) => x.id !== lib.id)) }, '移除'),
              ),
            );
          }),
        )
      : null,
  );

  // Import / Export Bundle Drawer
  let importInputEl;
  let exportSelectEl;
  const bundleDrawer = openDrawers.bundleDrawer
    ? el(
        'div',
        { className: 'panel-box', 'data-scroll-target': 'bundle-drawer' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '导入或导出风格档案'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('bundleDrawer') }, '收起'),
        ),
        allPacks.length
          ? el(
              'div',
              { className: 'inline-add-row' },
              (exportSelectEl = el(
                'select',
                {
                  className: 'input-field',
                  'aria-label': '选择要导出的风格档案',
                  value: state.lastExportPackKey || `${allPacks[0].source}:${allPacks[0].id}`,
                },
                ...allPacks.map((p) => {
                  const k = `${p.source}:${p.id}`;
                  return el('option', { value: k, selected: state.lastExportPackKey ? state.lastExportPackKey === k : false }, `${localizePack(p).subtitle}`);
                }),
              )),
              el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-outline',
                  onClick: async () => {
                    const [src, pid] = String(exportSelectEl.value || '').split(':');
                    if (pid) await actions.exportPackBundle(pid, src || 'builtin');
                  },
                },
                '导出到下方',
              ),
            )
          : null,
        (importInputEl = el('textarea', {
          className: 'textarea-code',
          'data-focus-key': 'bundle-import',
          rows: 5,
          placeholder: '粘贴风格档案 JSON 内容…',
          value: uiDrafts?.bundleImport ?? '',
          onInput: (e) => actions.setUiDraft('bundleImport', e.target.value),
        })),
        el(
          'div',
          { className: 'btn-row' },
          el(
            'button',
            {
              type: 'button',
              className: 'btn btn-ink',
              onClick: () => {
                const raw = importInputEl.value;
                if (!raw.trim()) {
                  actions.reportValidationError('请先粘贴风格档案内容再导入。');
                  return;
                }
                actions.importPackBundle(raw);
              },
            },
            '校验并存入个人库',
          ),
          (uiDrafts?.bundleImport || '').trim()
            ? el('button', { type: 'button', className: 'btn btn-outline', onClick: () => deliverAction(importInputEl.value, '导出的风格档案内容', actions) }, '复制导出内容')
            : null,
        ),
      )
    : null;

  const emptyMatchesBox = (filteredPacks.length === 0 && filteredLibraries.length === 0)
    ? el(
        'div',
        { className: 'empty-ledger-box' },
        el('p', { className: 'help-note' }, '没有匹配的风格，试试重置筛选或添加新样式。'),
        el('button', { type: 'button', className: 'btn btn-outline btn-compact', style: { alignSelf: 'flex-start' }, onClick: () => actions.resetFilters() }, '查看全部'),
      )
    : null;

  // Conditional Floating Compare Dock — STRICTLY HIDDEN at 0 selected!
  const compareDock = totalSelected > 0
    ? el(
        'footer',
        { className: 'compare-dock', 'aria-label': '已选风格对比栏' },
        el(
          'div',
          { className: 'compare-chips' },
          el('span', { className: 'badge badge-ink metric-num' }, `已选 ${totalSelected} 项`),
          ...chosenPackItems.slice(0, 3).map((item) =>
            el('button', { type: 'button', className: 'chip chip-editable', onClick: item.remove, title: '点击取消选择' }, `${item.shortLabel} ×`),
          ),
          ...chosenLibItems.slice(0, 2).map((item) =>
            el('button', { type: 'button', className: 'chip chip-ok', onClick: item.remove, title: '点击取消选择' }, `${item.shortLabel} ×`),
          ),
          el('button', { type: 'button', className: 'btn btn-ghost btn-compact', onClick: () => actions.clearDraftSelection() }, '清空'),
        ),
        el(
          'div',
          { className: 'btn-row' },
          chosenPackItems.length >= 2
            ? el(
                'button',
                {
                  type: 'button',
                  className: 'btn btn-outline',
                  onClick: () => actions.toggleDrawer('compareDrawer'),
                },
                openDrawers.compareDrawer ? '已展开双栏对比' : '双栏并排对比 →',
              )
            : el('span', { className: 'help-note' }, '再选 1 套即可双栏对比'),
          el(
            'button',
            { type: 'button', className: 'btn btn-primary', onClick: triggerGenerateDrafts },
            `按所选生成 ${draftCount} 套对比方案 →`,
          ),
        ),
      )
    : null;

  const resultsContainer = el(
    'div',
    { 'data-styles-results': '1' },
    comparePanel,
    emptyMatchesBox,
    filteredPacks.length > 0 ? el('div', { className: 'specimen-grid' }, ...styleCards) : null,
    librariesSection,
    compareDock,
  );

  return el(
    'div',
    { className: 'stack-view', 'data-styles-view': '1' },
    pageHeader,
    toolbar,
    addStyleDrawer,
    advancedFilterDrawer,
    visualTasteDrawer,
    bundleDrawer,
    resultsContainer,
  );
}

import { CATEGORY_LABELS } from '../../../core/store.js';
import { sanitizeDraftCount, uniqueSlug } from '../../../core/validators.js';
import { localizeDesignTool, localizePack, localizeTag } from '../copy-zh.js';
import { deliverAction, el, safeSwatch } from '../dom.js';

const QUICK_CATEGORIES = [
  ['all', '全部'],
  ['landing', 'Landing Page'],
  ['workbench', '工作台'],
  ['ledger', '工具 / 账本'],
  ['reading', '阅读'],
];

function buildCardThumbnailContent(pack, zh) {
  if (Array.isArray(pack.preview_images) && pack.preview_images.length > 0) {
    return el('img', {
      className: 'dribbble-thumb-img',
      src: pack.preview_images[0],
      alt: `${zh.subtitle} 预览图`,
    });
  }
  if (pack.card_preview_html) {
    return el(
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
    );
  }
  const light = pack.tokens?.light || {};
  return el(
    'div',
    {
      className: 'dribbble-type-fallback',
      style: {
        backgroundColor: safeSwatch(light['--ui-bg'], '#f6f4ec'),
        color: safeSwatch(light['--ui-text'], '#141413'),
      },
    },
    el('span', { className: 'dribbble-fallback-aa' }, 'Aa'),
    el(
      'span',
      {
        className: 'dribbble-fallback-pill',
        style: {
          backgroundColor: safeSwatch(light['--ui-accent'], '#d9381e'),
          color: safeSwatch(light['--ui-accent-contrast'], '#fffdf7'),
        },
      },
      zh.subtitle,
    ),
  );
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
    copy_voice: taste.copy_voice || '',
    newLike: '',
    newDislike: '',
  };

  const activeAdvancedCount = (sourceFilter !== 'all' ? 1 : 0) + (modeFilter !== 'all' ? 1 : 0) + (tagFilter ? 1 : 0);

  let urlInputEl;
  const addStyleDrawer = openDrawers.addStyleDrawer
    ? el(
        'div',
        { className: 'panel-box editorial-block', 'data-scroll-target': 'add-style-drawer' },
        el(
          'div',
          { className: 'card-head-row' },
          el('strong', {}, '添加新样式'),
          el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.toggleDrawer('addStyleDrawer') }, '收起'),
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
              className: 'btn btn-accent',
              onClick: () => {
                const rawUrl = urlInputEl.value.trim();
                const prompt = rawUrl
                  ? `/${cmdPrefix}-new-style 请拆解网站「${rawUrl}」的版式骨架、配色比例与字体节奏，生成预览后按我确认的名称与标签存成个人风格卡。`
                  : `/${cmdPrefix}-new-style 请问我想参考哪个网站，并帮我拆解存成个人风格卡。`;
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
                  `/${cmdPrefix}-new-style 我准备发送参考截图或设计稿，请引导我发送后拆解成可复用的个人风格卡。`,
                  '发截图/设计稿建新风格指令',
                  actions,
                  {
                    mode: 'quick',
                    title: 'MAUS · 截图建风格卡',
                    tags: ['maus-style'],
                  },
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
                  `/${cmdPrefix}-new-style 请分析我当前项目的配色、字体与布局，提取成一套可复用的个人风格卡。`,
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
        { className: 'panel-box editorial-block' },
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
          { className: 'filter-row' },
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
            { className: 'chip-row' },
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
      { className: 'chip-row' },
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
        { className: 'panel-box editorial-block' },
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

  // Zone 1: Fixed Top Filter Bar
  const topZone = el(
    'div',
    { className: 'picker-top-zone' },
    el(
      'div',
      { className: 'panel-box filter-panel' },
      el(
        'div',
        { className: 'picker-toolbar-row' },
        el('input', {
          type: 'search',
          className: 'input-field',
          'data-focus-key': 'styles-search',
          placeholder: '搜索风格或标签…',
          value: searchQuery,
          'aria-label': '搜索前端风格',
          onInput: (e) => actions.setSearchQuery(e.target.value),
        }),
        el(
          'button',
          {
            type: 'button',
            className: `btn ${openDrawers.addStyleDrawer ? 'btn-ink' : 'btn-accent'} btn-compact`,
            onClick: () => actions.toggleDrawer('addStyleDrawer'),
          },
          '+ 添加新样式',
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
            className: `btn ${openDrawers.visualTasteDrawer ? 'btn-ink' : 'btn-outline'} btn-compact`,
            onClick: () => actions.toggleDrawer('visualTasteDrawer'),
          },
          '视觉偏好',
        ),
      ),
      el(
        'div',
        { className: 'chip-group', role: 'group', 'aria-label': '常用场景筛选' },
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
              {
                type: 'button',
                className: 'filter-chip active',
                onClick: () => actions.setTagFilter(''),
              },
              `${localizeTag(tagFilter)} ×`,
            )
          : null,
        (categoryFilter !== 'all' || sourceFilter !== 'all' || modeFilter !== 'all' || tagFilter || searchQuery)
          ? el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.resetFilters() }, '清空筛选')
          : null,
      ),
    ),
  );

  // Zone 2: Dribbble-Style Visual Gallery Grid (Thumbnail = direct click target, 1-line micro-footer)
  const styleCards = filteredPacks.map((pack) => {
    const packKey = `${pack.source || 'builtin'}:${pack.id}`;
    const isChecked = draftPackIds.includes(packKey) || (pack.source === 'builtin' && draftPackIds.includes(pack.id));
    const zh = localizePack(pack);
    const light = pack.tokens?.light || {};
    const swatches = [light['--ui-bg'], light['--ui-text'], light['--ui-accent']].filter(Boolean);
    const firstTag = (pack.tags?.custom?.[0]) || localizeTag(pack.tags?.category?.[0] || '');

    return el(
      'article',
      { className: `dribbble-card ${isChecked ? 'selected' : ''}` },
      el(
        'button',
        {
          type: 'button',
          className: 'dribbble-thumb-btn',
          'aria-label': `打开「${zh.subtitle}」作品详情`,
          onClick: () => actions.navigate('styleDetail', packKey),
        },
        buildCardThumbnailContent(pack, zh),
        el(
          'div',
          { className: 'dribbble-hover-overlay', 'aria-hidden': 'true' },
          el('span', { className: 'dribbble-hover-title' }, zh.subtitle),
          firstTag ? el('span', { className: 'dribbble-hover-tag' }, firstTag) : null,
        ),
      ),
      el(
        'div',
        { className: 'dribbble-foot' },
        el(
          'div',
          { className: 'dribbble-foot-meta' },
          el('span', { className: 'dribbble-foot-name' }, zh.subtitle),
          pack.source === 'personal' ? el('span', { className: 'badge' }, '自存') : null,
          el(
            'span',
            { className: 'dribbble-dots', 'aria-hidden': 'true' },
            ...swatches.map((hex) => el('span', { className: 'swatch-dot-xs', style: { backgroundColor: safeSwatch(hex) } })),
          ),
        ),
        el(
          'label',
          { className: 'draft-check' },
          el('input', {
            type: 'checkbox',
            checked: isChecked,
            onChange: () => actions.toggleDraftPack(packKey),
          }),
          el('span', {}, isChecked ? '已选' : '选入'),
        ),
      ),
    );
  });

  const addNewCard = el(
    'button',
    {
      type: 'button',
      className: 'add-style-card',
      onClick: () => {
        actions.navigate('styles', '', { openDrawer: 'addStyleDrawer', scrollTo: 'add-style-drawer' });
      },
    },
    el('span', { className: 'badge badge-ink' }, '+ 添加新样式'),
    el('strong', { style: { fontSize: '15px' } }, '收入新的参考风格'),
    el('span', { className: 'card-summary' }, '粘贴网站链接或发送参考图，拆解入库。'),
  );

  // Clean External Design Libraries (no parenthetical excuses)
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
        { className: 'subform-box' },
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
              className: 'btn btn-accent',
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
                const tagsArr = libTagsEl.value
                  .split(/[,，]/)
                  .map((s) => s.trim())
                  .filter(Boolean);
                const next = [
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
                ];
                actions.saveDesignLibraries(next, { resetForm: true });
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
    'article',
    { className: 'panel-box tools-section' },
    el(
      'div',
      { className: 'block-head' },
      el('h2', { className: 'section-heading' }, '外部设计库'),
      el(
        'button',
        {
          type: 'button',
          className: `btn ${openDrawers.linkLibraryDrawer ? 'btn-ink' : 'btn-accent'} btn-compact`,
          onClick: () => actions.toggleDrawer('linkLibraryDrawer'),
        },
        openDrawers.linkLibraryDrawer ? '收起' : '+ 接入我的外部库',
      ),
    ),
    connectedDesignTools.length
      ? el(
          'div',
          { className: 'chip-row' },
          ...connectedDesignTools.map((t) => el('span', { className: 'chip chip-ok' }, localizeDesignTool(t).name)),
        )
      : null,
    linkLibraryForm,
    filteredLibraries.length
      ? el(
          'div',
          { className: 'tools-grid' },
          ...filteredLibraries.map((lib) => {
            const libChecked = draftLibraryIds.includes(lib.id);
            const directPrompt = `/${cmdPrefix} 请通过「${lib.tool_name || lib.tool_id}」读取我的设计库「${lib.name}」（位置：${lib.location}${lib.note ? `，备注：${lib.note}` : ''}），按其规范制作界面。`;
            return el(
              'article',
              { className: `panel-box tool-card ${libChecked ? 'selected' : ''}` },
              el(
                'div',
                { className: 'card-head-row' },
                el('h3', { className: 'card-title' }, lib.name),
                el('span', { className: 'badge badge-ink' }, lib.tool_name || lib.tool_id),
              ),
              el('p', { className: 'mono-sm' }, lib.location),
              lib.note ? el('p', { className: 'card-summary' }, lib.note) : null,
              (lib.tags || []).length
                ? el('div', { className: 'chip-row' }, ...lib.tags.map((t) => el('span', { className: 'chip' }, t)))
                : null,
              el(
                'div',
                { className: 'card-actions' },
                el(
                  'label',
                  { className: 'draft-check' },
                  el('input', {
                    type: 'checkbox',
                    checked: libChecked,
                    onChange: () => actions.toggleDraftLibrary(lib.id),
                  }),
                  el('span', {}, libChecked ? '已选' : '选入'),
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-outline btn-compact',
                    onClick: () => deliverAction(directPrompt, `读取外部库「${lib.name}」指令`, actions),
                  },
                  '按此库出稿',
                ),
                el(
                  'button',
                  {
                    type: 'button',
                    className: 'btn btn-danger btn-compact',
                    onClick: () => actions.saveDesignLibraries(designLibraries.filter((x) => x.id !== lib.id)),
                  },
                  '移除',
                ),
              ),
            );
          }),
        )
      : null,
  );

  // L2: Export & Import Bundle Drawer
  let importInputEl;
  let exportSelectEl;
  const bundleDrawer = el(
    'details',
    {
      className: 'panel-box disclosure-box',
      'data-scroll-target': 'bundle-drawer',
      open: Boolean(openDrawers?.bundleDrawer),
      onToggle: (e) => actions.setDrawerOpen('bundleDrawer', e.target.open),
    },
    el('summary', { className: 'disclosure-summary' }, '导入或导出风格档案'),
    el(
      'div',
      { className: 'disclosure-body' },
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
                return el(
                  'option',
                  { value: k, selected: state.lastExportPackKey ? state.lastExportPackKey === k : false },
                  `${localizePack(p).subtitle}`,
                );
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
          ? el(
              'button',
              {
                type: 'button',
                className: 'btn btn-outline',
                onClick: () => deliverAction(importInputEl.value, '导出的风格档案内容', actions),
              },
              '复制导出内容',
            )
          : null,
      ),
    ),
  );

  const emptyMatchesBox = (filteredPacks.length === 0 && filteredLibraries.length === 0)
    ? el(
        'div',
        { className: 'panel-box empty-state' },
        el('p', {}, '没有匹配的风格，试试重置筛选或添加新样式。'),
        el('button', { type: 'button', className: 'btn btn-outline', onClick: () => actions.resetFilters() }, '查看全部'),
      )
    : (filteredPacks.length === 0 && filteredLibraries.length > 0
        ? el('p', { className: 'help-note' }, `已命中下方 ${filteredLibraries.length} 个外部设计库。`)
        : null);

  const scrollZone = el(
    'div',
    { className: 'picker-scroll-zone' },
    addStyleDrawer,
    advancedFilterDrawer,
    visualTasteDrawer,
    emptyMatchesBox,
    filteredPacks.length > 0 ? el('div', { className: 'styles-grid' }, ...styleCards, addNewCard) : null,
    librariesSection,
    bundleDrawer,
  );

  // Zone 3: Persistent Bottom Bar
  const chosenPackItems = draftPackIds.map((k) => {
    const hasSrc = k.includes(':');
    const src = hasSrc ? k.split(':', 2)[0] : 'builtin';
    const cleanId = hasSrc ? k.split(':', 2)[1] : k;
    const found = allPacks.find((p) => (p.source || 'builtin') === src && p.id === cleanId)
      || allPacks.find((p) => p.id === cleanId);
    const shortName = found ? localizePack(found).subtitle : cleanId;
    return {
      key: k,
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
  const bottomFooter = el(
    'footer',
    { className: 'picker-footer', 'aria-label': '已选风格与方案生成栏' },
    el(
      'div',
      { className: 'picker-selected-strip' },
      el('span', { className: 'badge badge-ink metric-num' }, `已选 ${totalSelected} 项`),
      ...(totalSelected
        ? [
            ...chosenPackItems.slice(0, 3).map((item) =>
              el(
                'button',
                { type: 'button', className: 'chip chip-editable', onClick: item.remove, title: '点击取消选择' },
                `${item.shortLabel} ×`,
              ),
            ),
            ...chosenLibItems.slice(0, 2).map((item) =>
              el(
                'button',
                { type: 'button', className: 'chip chip-ok', onClick: item.remove, title: '点击取消选择' },
                `${item.shortLabel} ×`,
              ),
            ),
            totalSelected > 5 ? el('span', { className: 'help-note' }, `等 ${totalSelected} 项`) : null,
            el('button', { type: 'button', className: 'btn btn-outline btn-compact', onClick: () => actions.clearDraftSelection() }, '清空'),
          ]
        : [el('span', { className: 'help-note' }, '勾选上方卡片或外部库后可一次对比多套初稿')]),
    ),
    el(
      'div',
      { className: 'picker-footer-row' },
      el(
        'div',
        { className: 'count-group', role: 'group', 'aria-label': '生成数量' },
        ...[3, 5].map((n) =>
          el(
            'button',
            {
              type: 'button',
              className: `filter-chip ${draftCount === n ? 'active' : ''}`,
              onClick: () => actions.setDraftCount(n),
            },
            `${n} 套`,
          ),
        ),
        (draftCountEl = el('input', {
          type: 'number',
          min: 1,
          max: 30,
          className: 'input-num',
          'data-focus-key': 'draft-count',
          value: uiDrafts?.draftCountRaw ?? String(draftCount),
          'aria-label': '自定义生成数量',
          onInput: (e) => actions.setUiDraft('draftCountRaw', e.target.value),
          onChange: (e) => actions.setDraftCount(e.target.value),
          onBlur: (e) => actions.setDraftCount(e.target.value),
        })),
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'btn btn-accent',
          onClick: () => {
            const rawVal = draftCountEl?.value;
            const finalCount = rawVal !== undefined ? sanitizeDraftCount(rawVal) : draftCount;
            if (finalCount !== draftCount) actions.setDraftCount(finalCount);
            const finalPrompt = `/${cmdPrefix} 请参考 [${chosenSummary}]，为当前项目生成 ${finalCount} 套布局不同的界面初稿，并汇总到可批注的对比画板里供我挑选。`;
            deliverAction(finalPrompt, `生成 ${finalCount} 套对比初稿指令`, actions, { mode: 'current' });
          },
        },
        `生成 ${draftCount} 套对比方案`,
      ),
    ),
    diminishingReturnsNote ? el('p', { className: 'warn-inline' }, diminishingReturnsNote) : null,
  );

  return el('section', { className: 'picker-view' }, topZone, scrollZone, bottomFooter);
}
